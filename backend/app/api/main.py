"""Sander LPR — independent, observation-only facility engineering service."""
from __future__ import annotations

import logging
import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "frontend" / "dist"
load_dotenv(ROOT / ".env")

# Load configuration before importing persistence and the shared runtime.
from .. import accounts, storage  # noqa: E402
from ..http_boundary import trusted_local_host, local_ports, SECURITY_HEADERS  # noqa: E402
from .runtime import cameras, recognizer  # noqa: E402
from .security import local_passwordless_mode, sessions, login_attempts  # noqa: E402
from .routes import (  # noqa: E402
    auth, vehicles, cameras as camera_routes, history,
    accounts as account_routes, reports as report_routes, recognition, system, gate_policy, lane_policy, visitors, safety,
)

logger = logging.getLogger("sander-lpr.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    if os.getenv("LPR_DEPLOYMENT_MODE", "bench").strip().lower() != "bench":
        raise RuntimeError("Production mode unavailable: SQL Server / EMS integration not accepted")
    password = os.getenv("LPR_ADMIN_PASSWORD", "")
    storage.init_db()
    from ..gate_simulation import recover
    recover()
    if not local_passwordless_mode() and not storage.one("SELECT id FROM users LIMIT 1") and (
            len(password) < 12 or password == "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD"):
        raise RuntimeError("Create a named administrator or set a unique temporary bootstrap password")
    sessions.clear()
    login_attempts.clear()
    storage.purge_old_events()
    storage.purge_crops()
    if hasattr(recognizer, 'reset'):
        recognizer.reset()
    if os.getenv("LPR_RECOGNITION_MODE","thread").strip().lower()!="service":
        for camera in storage.rows("SELECT * FROM cameras WHERE enabled=1"):
            cameras.restart(camera=camera)
    else:
        from ..recognition_link import settings
        settings()
    async def retention_loop():
        while True:
            await asyncio.sleep(3600)
            try:
                await asyncio.to_thread(storage.purge_crops)
                await asyncio.to_thread(storage.purge_old_events)
            except Exception:
                logger.error("RETENTION_CLEANUP_FAILED")
    from .. import operational_alarms
    stop_alarms=asyncio.Event()
    def poll_alarms():
        configured=storage.rows("SELECT id,name,zone,enabled FROM cameras ORDER BY id")
        current=operational_alarms.collect(configured,cameras.info,storage.DB_PATH)
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            operational_alarms.sync_sqlite(conn,current)
    async def alarm_loop():
        while not stop_alarms.is_set():
            try:await asyncio.to_thread(poll_alarms)
            except Exception:logger.error("ALARM_MONITOR_FAILED")
            try:await asyncio.wait_for(stop_alarms.wait(),10)
            except asyncio.TimeoutError:pass
    alarm_task=asyncio.create_task(alarm_loop())
    cleanup_task=asyncio.create_task(retention_loop())
    logger.info('SERVICE_STARTED mode=OBSERVE_ONLY')
    try:
        yield
    finally:
        stop_alarms.set()
        await alarm_task
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        cameras.shutdown()
        if hasattr(recognizer, 'close'):
            recognizer.close()
        logger.info('SERVICE_STOPPED')


app = FastAPI(title="Sander Facility Engineering | License Plate Recognition", version="4.0.0",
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
    if local_passwordless_mode() and not trusted_local_host(request.headers.get("host"), local_ports()):
        return JSONResponse(status_code=403, content={"detail":"Untrusted localhost Host"})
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
            logger.error("AUDIT_WRITE_FAILED")
            response.headers["X-LPR-Audit"] = "write-failed"
    for key,value in SECURITY_HEADERS.items():
        response.headers[key] = value
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


for router_module in (auth, vehicles, camera_routes, history, account_routes, report_routes, recognition, system, gate_policy, lane_policy, visitors, safety):
    app.include_router(router_module.router)


@app.get("/api/public-config")
def public_config():
    return {"identity":"LOCAL","backend":"SQLITE_BENCH"}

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
