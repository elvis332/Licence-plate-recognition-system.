"""Sander LPR — independent, observation-only facility engineering service."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import cv2
import numpy as np
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

load_dotenv(Path(__file__).resolve().parents[3] / ".env")
from .. import storage, accounts, reports  # noqa: E402 — environment loaded before DB path
from ..cameras import CameraManager  # noqa: E402
from ..recognition import Recognizer, RecognitionUnavailable, RecognitionError, is_valid_plate, normalize_plate  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "frontend" / "dist"
from .runtime import cameras, recognizer
from .security import local_passwordless_mode, sessions, login_attempts
from .routes import auth, vehicles, cameras as camera_routes, history, accounts as account_routes, reports as report_routes, recognition, system

@asynccontextmanager
async def lifespan(app: FastAPI):
    password = os.getenv("LPR_ADMIN_PASSWORD", "")
    storage.init_db()
    if not local_passwordless_mode() and not storage.one("SELECT id FROM users LIMIT 1") and (
            len(password) < 12 or password == "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD"):
        raise RuntimeError("Create a named administrator or set a unique temporary bootstrap password")
    sessions.clear()
    login_attempts.clear()
    storage.purge_old_events()
    for camera in storage.rows("SELECT * FROM cameras WHERE enabled=1"):
        cameras.restart(camera=camera)
    try:
        yield
    finally:
        cameras.shutdown()


app = FastAPI(title="Sander Facility Engineering | License Plate Recognition", version="0.9.0",
              lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/assets", StaticFiles(directory=WEB / "assets", check_dir=False), name="assets")


@app.exception_handler(RequestValidationError)
async def safe_validation_errors(request: Request, exc: RequestValidationError):
    # Validation errors otherwise echo submitted values (including passwords and
    # RTSP credentials). Return only field location and a safe generic message.
    return JSONResponse(status_code=422, content={"detail":"Invalid input; check the required fields",
        "fields":[{"location":list(error.get("loc",())), "type":error.get("type","invalid")} for error in exc.errors()]})


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    actor = getattr(request.state, "actor", None)
    path = request.url.path
    if actor and request.method in ("POST","PUT","DELETE") and (
            path.startswith("/api/vehicles") or path.startswith("/api/cameras")
            or path == "/api/recognition/image"):
        try:
            accounts.audit(actor,request.method,path,response.status_code)
        except Exception:
            # Do not misreport a completed change as failed, or log request data.
            import logging
            logging.getLogger("sander-lpr").error("AUDIT_WRITE_FAILED")
            response.headers["X-LPR-Audit"] = "write-failed"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


for router_module in (auth, vehicles, camera_routes, history, account_routes, report_routes, recognition, system):
    app.include_router(router_module.router)


@app.get("/sander-logo.png")
def company_logo():
    logo = WEB / "sander-logo.png"
    if not logo.is_file():
        logo = ROOT / "frontend" / "public" / "sander-logo.png"
    if not logo.is_file():
        raise HTTPException(404, "Sander brand asset is not installed")
    return FileResponse(logo, media_type="image/png")


@app.get("/")
def index():
    index_file = WEB / "index.html"
    if not index_file.is_file():
        return Response(
            content="Frontend not built yet. Run: cd frontend; npm install; npm run build",
            media_type="text/plain", status_code=503,
        )
    return FileResponse(index_file)
