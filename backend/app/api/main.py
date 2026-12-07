"""Sander LPR v0.1 — independent, observation-only facility engineering service."""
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
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

load_dotenv()
from .. import storage  # noqa: E402 — environment loaded before DB path
from ..cameras import CameraManager  # noqa: E402
from ..recognition import Recognizer, RecognitionUnavailable, RecognitionError, is_valid_plate, normalize_plate  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WEB = ROOT / "frontend" / "dist"
SESSION_COOKIE = "sander_lpr_session"
SESSION_SECONDS = 12 * 60 * 60
sessions: dict[str, tuple[float, str]] = {}
login_attempts: dict[str, list[float]] = {}
recognizer = Recognizer()


def local_passwordless_mode() -> bool:
    """Pilot convenience ONLY; passwordless API access is permitted from loopback."""
    return os.getenv("LPR_LOCAL_NO_AUTH", "true").strip().lower() in ("1", "yes", "true")


def is_loopback_request(request: Request) -> bool:
    import ipaddress
    try:
        return bool(request.client and ipaddress.ip_address(request.client.host).is_loopback)
    except ValueError:
        return False


def record_plate(plate: str, zone: str, direction: str, camera_id: int, confidence: float) -> None:
    storage.log_event(plate, zone, confidence, camera_id, "CAMERA", direction)


cameras = CameraManager(recognizer, record_plate)


@asynccontextmanager
async def lifespan(app: FastAPI):
    password = os.getenv("LPR_ADMIN_PASSWORD", "")
    if not local_passwordless_mode() and (len(password) < 12 or password == "REPLACE_WITH_A_LONG_UNIQUE_PASSWORD"):
        raise RuntimeError("Set LPR_ADMIN_PASSWORD to a unique password of 12+ characters in .env")
    storage.init_db()
    storage.purge_old_events()
    for camera in storage.rows("SELECT * FROM cameras WHERE enabled=1"):
        cameras.restart(camera=camera)
    try:
        yield
    finally:
        cameras.shutdown()


app = FastAPI(title="Sander Facility Engineering | License Plate Recognition", version="0.3.0",
              lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/assets", StaticFiles(directory=WEB / "assets", check_dir=False), name="assets")


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def require_auth(request: Request) -> tuple[float, str]:
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
                raise HTTPException(403, "Cross-site changes are not allowed")
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlsplit as parse_origin
                parsed = parse_origin(origin)
                try:
                    trusted_port = parsed.port in (8000, 5173)
                except ValueError:
                    trusted_port = False
                if (parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost")
                        or not trusted_port):
                    raise HTTPException(403, "Untrusted local pilot origin")
        return (float("inf"), "local")
    token = request.cookies.get(SESSION_COOKIE, "")
    session = sessions.get(token) if token else None
    if not session or session[0] <= time.time():
        if token:
            sessions.pop(token, None)
        raise HTTPException(401, "Login required")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not hmac.compare_digest(supplied, session[1]):
            raise HTTPException(403, "Invalid CSRF token")
    return session


class LoginIn(BaseModel):
    password: str


@app.post("/api/login")
def login(data: LoginIn, request: Request):
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        return {"authenticated": True, "csrf": "local", "local_no_auth": True}
    remote = request.client.host if request.client else "unknown"
    now = time.time()
    history = [stamp for stamp in login_attempts.get(remote, []) if now - stamp < 600]
    if len(history) >= 8:
        raise HTTPException(429, "Too many attempts; try again later")
    expected = os.getenv("LPR_ADMIN_PASSWORD", "")
    # Compare fixed-length digests; never log a password.
    valid = len(expected) >= 12 and hmac.compare_digest(
        hashlib.sha256(data.password.encode()).digest(),
        hashlib.sha256(expected.encode()).digest(),
    )
    if not valid:
        login_attempts[remote] = (history + [now])[-8:]
        raise HTTPException(401, "Invalid credentials")
    login_attempts.pop(remote, None)
    token, csrf = secrets.token_urlsafe(40), secrets.token_urlsafe(32)
    sessions[token] = (now + SESSION_SECONDS, csrf)
    response = JSONResponse({"authenticated": True, "csrf": csrf})
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, samesite="strict",
        secure=os.getenv("LPR_SECURE_COOKIES", "false").lower() == "true",
        max_age=SESSION_SECONDS, path="/",
    )
    return response


@app.get("/api/me")
def me(session=Depends(require_auth)):
    return {"authenticated": True, "csrf": session[1], "mode": "OBSERVE_ONLY",
            "local_no_auth": local_passwordless_mode()}


@app.post("/api/logout")
def logout(request: Request, session=Depends(require_auth)):
    if local_passwordless_mode():
        return {"ok": True}
    sessions.pop(request.cookies.get(SESSION_COOKIE, ""), None)
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


class VehicleInput(BaseModel):
    plate: str = Field(min_length=5, max_length=16)
    owner: str = Field(default="", max_length=120)
    zones: Literal["B1", "FRONT", "BOTH"] = "BOTH"
    active: bool = True
    expires_on: date | None = None

    @field_validator("plate")
    @classmethod
    def plate_format(cls, value: str):
        plate = normalize_plate(value)
        if not is_valid_plate(plate):
            raise ValueError("Enter a supported Taiwan plate, e.g. ABC-1234 or 1234-AB")
        return plate


@app.get("/api/vehicles")
def list_vehicles(session=Depends(require_auth)):
    return [storage.normalize_record(row) for row in
            storage.rows("SELECT * FROM vehicles ORDER BY plate")]


@app.post("/api/vehicles", status_code=201)
def create_vehicle(data: VehicleInput, session=Depends(require_auth)):
    try:
        ident = storage.execute(
            "INSERT INTO vehicles (plate,owner,zones,active,expires_on,created_at) VALUES (?,?,?,?,?,?)",
            (data.plate, data.owner.strip(), data.zones, int(data.active),
             data.expires_on.isoformat() if data.expires_on else None, storage.utcnow()),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Plate is already registered") from None
    return storage.normalize_record(storage.one("SELECT * FROM vehicles WHERE id=?", (ident,)))


@app.put("/api/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: int, data: VehicleInput, session=Depends(require_auth)):
    if not storage.one("SELECT id FROM vehicles WHERE id=?", (vehicle_id,)):
        raise HTTPException(404, "Vehicle not found")
    try:
        storage.execute(
            "UPDATE vehicles SET plate=?,owner=?,zones=?,active=?,expires_on=? WHERE id=?",
            (data.plate, data.owner.strip(), data.zones, int(data.active),
             data.expires_on.isoformat() if data.expires_on else None, vehicle_id),
        )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Plate is already registered") from None
    return storage.normalize_record(storage.one("SELECT * FROM vehicles WHERE id=?", (vehicle_id,)))


@app.delete("/api/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int, session=Depends(require_auth)):
    with storage.db() as conn:
        if not conn.execute("DELETE FROM vehicles WHERE id=?", (vehicle_id,)).rowcount:
            raise HTTPException(404, "Vehicle not found")
    return {"deleted": True}


class CameraInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    zone: Literal["B1", "FRONT"]
    direction: Literal["ENTRY", "EXIT", "UNSPECIFIED"] = "UNSPECIFIED"
    source: str = Field(min_length=1, max_length=2048)
    enabled: bool = True

    @field_validator("source")
    @classmethod
    def source_format(cls, value: str):
        source = value.strip()
        if source.isdigit() and 0 <= int(source) <= 10:
            return source
        if urlsplit(source).scheme in ("rtsp", "http", "https") and urlsplit(source).hostname:
            return source
        raise ValueError("Use a USB camera index (0–10) or an RTSP/HTTP(S) URL")


def camera_public(record: dict) -> dict:
    result = storage.normalize_record(record)
    source = str(result.pop("source"))
    if source.isdigit():
        result["source_label"] = f"USB camera {source}"
    else:
        parts = urlsplit(source)
        result["source_label"] = f"{parts.scheme.upper()} • {parts.hostname or 'network camera'}"
    result.update(cameras.info(result["id"]))
    return result


@app.get("/api/cameras")
def list_cameras(session=Depends(require_auth)):
    return [camera_public(row) for row in storage.rows("SELECT * FROM cameras ORDER BY zone,id")]


@app.post("/api/cameras", status_code=201)
def create_camera(data: CameraInput, session=Depends(require_auth)):
    ident = storage.execute(
        "INSERT INTO cameras(name,zone,direction,source,enabled,created_at) VALUES (?,?,?,?,?,?)",
        (data.name.strip(), data.zone, data.direction, data.source, int(data.enabled), storage.utcnow()),
    )
    record = storage.one("SELECT * FROM cameras WHERE id=?", (ident,))
    cameras.restart(camera=record)
    return camera_public(record)


@app.delete("/api/cameras/{camera_id}")
def delete_camera(camera_id: int, session=Depends(require_auth)):
    cameras.restart(camera_id=camera_id)
    with storage.db() as conn:
        if not conn.execute("DELETE FROM cameras WHERE id=?", (camera_id,)).rowcount:
            raise HTTPException(404, "Camera not found")
    return {"deleted": True}


@app.get("/api/cameras/{camera_id}/frame.jpg")
def camera_frame(camera_id: int, session=Depends(require_auth)):
    if not storage.one("SELECT id FROM cameras WHERE id=?", (camera_id,)):
        raise HTTPException(404, "Camera not found")
    jpg = cameras.jpeg(camera_id)
    if not jpg:
        raise HTTPException(503, "Camera frame not available")
    return Response(content=jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/events")
def list_events(limit: int = 75, session=Depends(require_auth)):
    storage.purge_old_events()
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id ORDER BY events.id DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    )


@app.get("/api/events/live")
def live_events(limit: int = 200, session=Depends(require_auth)):
    """Read-only fast poll: no retention DELETE or permission-cache shortcut."""
    retention = max(1, min(int(os.getenv("LPR_RETENTION_DAYS", "30")), 365))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention)).isoformat(timespec="seconds")
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id WHERE events.occurred_at>=? "
        "ORDER BY events.id DESC LIMIT ?", (cutoff, max(1, min(limit, 200))),
    )


@app.get("/api/overview")
def overview(session=Depends(require_auth)):
    storage.purge_old_events()
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
    stats = storage.one(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN decision='AUTHORIZED' THEN 1 ELSE 0 END) AS authorized, "
        "SUM(CASE WHEN decision='DENIED' THEN 1 ELSE 0 END) AS denied "
        "FROM events WHERE occurred_at>=? AND source_kind='CAMERA'", (since,),
    )
    return {
        "mode": "OBSERVE_ONLY",
        "registered_vehicles": storage.one("SELECT COUNT(*) AS n FROM vehicles WHERE active=1")["n"],
        "cameras": len(cameras.workers),
        "healthy_cameras": sum(
            cameras.info(camera_id)["status"] in ("LIVE", "VIDEO_ONLY")
            for camera_id in cameras.workers
        ),
        "events_24h": stats["total"] or 0,
        "authorized_24h": stats["authorized"] or 0,
        "denied_24h": stats["denied"] or 0,
        "ocr_installed": recognizer.available(),
        "ocr_status": ("NOT_INSTALLED" if not recognizer.available() else recognizer.last_status),
        "ocr_last_inference_at": recognizer.last_inference_at,
    }


class PreviewInput(BaseModel):
    plate: str
    zone: Literal["B1", "FRONT"]


@app.post("/api/decisions/preview")
def preview_decision(data: PreviewInput, session=Depends(require_auth)):
    plate = normalize_plate(data.plate)
    if not is_valid_plate(plate):
        raise HTTPException(422, "Plate does not match supported patterns")
    return {"plate": plate, "zone": data.zone, "decision": storage.decision(plate, data.zone),
            "gate_command_sent": False}


@app.post("/api/recognition/image")
async def recognize_image(
    file: UploadFile = File(...), zone: Literal["B1", "FRONT"] = Form("B1"),
    session=Depends(require_auth),
):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "JPEG, PNG or WebP image required")
    payload = await file.read(6 * 1024 * 1024 + 1)
    if len(payload) > 6 * 1024 * 1024:
        raise HTTPException(413, "Maximum image size is 6 MB")
    frame = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(422, "Unable to decode image")
    if frame.shape[0] * frame.shape[1] > 20_000_000:
        raise HTTPException(413, "Image dimensions are too large")
    try:
        matches = recognizer.recognize(frame)
    except RecognitionUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    except RecognitionError:
        raise HTTPException(503, "OCR engine failed; review service logs and configuration") from None
    # Test uploads are flagged TEST and never counted as live gate observations.
    results = [storage.log_event(match.plate, zone, match.confidence, source_kind="TEST")
               for match in matches]
    return {"matches": results, "gate_command_sent": False, "image_stored": False}


@app.get("/api/access-points")
def access_points(session=Depends(require_auth)):
    # Explicitly declares that neither physical gate has an output connection.
    return [
        {"zone": "B1", "name": "Basement rolling shutter",
         "equipment": "EXISTING_UNVERIFIED", "integration": "NOT_CONNECTED", "control_enabled": False},
        {"zone": "FRONT", "name": "Front parking barrier",
         "equipment": "PROPOSED_NOT_INSTALLED", "integration": "NOT_CONNECTED", "control_enabled": False},
    ]


@app.get("/api/health")
def health():
    return {"service": "sander-lpr", "status": "ok", "mode": "OBSERVE_ONLY"}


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
