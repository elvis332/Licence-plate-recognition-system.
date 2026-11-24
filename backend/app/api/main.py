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
SESSION_COOKIE = "sander_lpr_session"
SESSION_SECONDS = 12 * 60 * 60
sessions: dict[str, tuple[float, str, str, str, int]] = {}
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


app = FastAPI(title="Sander Facility Engineering | License Plate Recognition", version="0.8.0",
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


def require_auth(request: Request) -> tuple[float, str, str, str, int]:
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
                raise HTTPException(403, "Cross-site changes are not allowed")
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlsplit as parse_origin
                try:
                    parsed = parse_origin(origin)
                    trusted_port = parsed.port in (
                        int(os.getenv("LPR_API_PORT", "8000")),
                        int(os.getenv("LPR_WEB_PORT", "5173")),
                    )
                    trusted_origin = (parsed.scheme == "http" and
                                      parsed.hostname in ("127.0.0.1", "localhost") and trusted_port)
                except ValueError:
                    trusted_origin = False
                if not trusted_origin:
                    raise HTTPException(403, "Untrusted local pilot origin")
        request.state.actor = "LOCAL_PILOT"
        return (float("inf"), "local", "LOCAL_PILOT", "ADMIN", 0)
    token = request.cookies.get(SESSION_COOKIE, "")
    session = sessions.get(token) if token else None
    if not session or session[0] <= time.time():
        if token:
            sessions.pop(token, None)
        raise HTTPException(401, "Login required")
    if session[2] == "BOOTSTRAP":
        if storage.one("SELECT id FROM users LIMIT 1"):
            sessions.pop(token, None)
            raise HTTPException(401, "Named accounts now required; sign in again")
    else:
        account = storage.one("SELECT active,role,version FROM users WHERE username=?", (session[2],))
        if not account or not account["active"] or account["version"] != session[4]:
            sessions.pop(token, None)
            raise HTTPException(401, "Session revoked; sign in again")
    request.state.actor = session[2]
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not hmac.compare_digest(supplied, session[1]):
            raise HTTPException(403, "Invalid CSRF token")
    return session


def require_admin(session=Depends(require_auth)):
    if session[3] != "ADMIN":
        raise HTTPException(403, "Administrator permission required")
    return session


def require_operator(session=Depends(require_auth)):
    if session[3] not in ("ADMIN", "OPERATOR"):
        raise HTTPException(403, "Operator permission required")
    return session


class LoginIn(BaseModel):
    username: str = Field(default="admin", max_length=64)
    password: str = Field(max_length=256)


@app.post("/api/login")
def login(data: LoginIn, request: Request):
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        return {"authenticated": True, "csrf": "local", "local_no_auth": True,
                "username":"LOCAL_PILOT","role":"ADMIN"}
    remote = request.client.host if request.client else "unknown"
    now = time.time()
    history = [stamp for stamp in login_attempts.get(remote, []) if now - stamp < 600]
    if len(history) >= 8:
        raise HTTPException(429, "Too many attempts; try again later")
    username = data.username.strip().lower()
    account = storage.one("SELECT * FROM users WHERE username=?", (username,))
    named = storage.one("SELECT id FROM users LIMIT 1")
    if named:
        valid = bool(account and account["active"] and accounts.verify(data.password, account["password_hash"]))
        actor, role, version = (account["username"], account["role"], account["version"]) if account else ("UNKNOWN","VIEWER",0)
    else:
        expected = os.getenv("LPR_ADMIN_PASSWORD", "")
        valid = username == "admin" and len(expected) >= 12 and hmac.compare_digest(
            hashlib.sha256(data.password.encode()).digest(), hashlib.sha256(expected.encode()).digest())
        actor, role, version = "BOOTSTRAP", "ADMIN", 0
    if not valid:
        login_attempts[remote] = (history + [now])[-8:]
        accounts.audit("UNKNOWN", "LOGIN_FAILED", "login", 401)
        raise HTTPException(401, "Invalid credentials")
    login_attempts.pop(remote, None)
    token, csrf = secrets.token_urlsafe(40), secrets.token_urlsafe(32)
    accounts.audit(actor,"LOGIN","login",200)
    sessions[token] = (now + SESSION_SECONDS, csrf, actor, role, version)
    response = JSONResponse({"authenticated": True, "csrf": csrf, "username":actor,"role":role})
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, samesite="strict",
        secure=os.getenv("LPR_SECURE_COOKIES", "false").lower() == "true",
        max_age=SESSION_SECONDS, path="/",
    )
    return response


@app.get("/api/me")
def me(session=Depends(require_auth)):
    return {"authenticated": True, "csrf": session[1], "mode": "OBSERVE_ONLY",
            "local_no_auth": local_passwordless_mode(), "username":session[2],"role":session[3]}


@app.post("/api/logout")
def logout(request: Request, session=Depends(require_auth)):
    if local_passwordless_mode():
        return {"ok": True}
    accounts.audit(session[2],"LOGOUT","logout",200)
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
def create_vehicle(data: VehicleInput, session=Depends(require_operator)):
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
def update_vehicle(vehicle_id: int, data: VehicleInput, session=Depends(require_operator)):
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
def delete_vehicle(vehicle_id: int, session=Depends(require_operator)):
    with storage.db() as conn:
        if not conn.execute("DELETE FROM vehicles WHERE id=?", (vehicle_id,)).rowcount:
            raise HTTPException(404, "Vehicle not found")
    return {"deleted": True}


def valid_camera_source(value: str) -> str:
    """Accept ordinary USB camera indexes or documented camera stream URLs."""
    value = value.strip()
    if value.isdigit() and 0 <= int(value) <= 10:
        return value
    parsed = urlsplit(value)
    if parsed.scheme in ("rtsp", "http", "https") and parsed.hostname:
        return value
    raise ValueError("Use a USB camera index (0–10) or an RTSP/HTTP(S) URL")


class CameraSettings(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    zone: Literal["B1", "FRONT"]
    direction: Literal["ENTRY", "EXIT", "UNSPECIFIED"] = "UNSPECIFIED"
    enabled: bool = True
    roi_left: int = Field(default=0, ge=0, le=90)
    roi_top: int = Field(default=0, ge=0, le=90)
    roi_width: int = Field(default=100, ge=10, le=100)
    roi_height: int = Field(default=100, ge=10, le=100)

    @model_validator(mode="after")
    def roi_bounds(self):
        if self.roi_left + self.roi_width > 100 or self.roi_top + self.roi_height > 100:
            raise ValueError("Recognition region must fit inside the video frame")
        return self


class CameraInput(CameraSettings):
    source: str = Field(min_length=1, max_length=2048)

    @field_validator("source")
    @classmethod
    def source_format(cls, value: str):
        return valid_camera_source(value)


class CameraUpdate(CameraSettings):
    source: str | None = Field(default=None, max_length=2048)

    @field_validator("source")
    @classmethod
    def source_format(cls, value: str | None):
        # The saved RTSP URL (which may contain credentials) is never sent to the UI.
        # Empty source when editing means keep the existing camera connection.
        return valid_camera_source(value) if value and value.strip() else None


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
def create_camera(data: CameraInput, session=Depends(require_admin)):
    ident = storage.execute(
        """INSERT INTO cameras(name,zone,direction,source,enabled,created_at,
                               roi_left,roi_top,roi_width,roi_height)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (data.name.strip(), data.zone, data.direction, data.source, int(data.enabled),
         storage.utcnow(), data.roi_left, data.roi_top, data.roi_width, data.roi_height),
    )
    record = storage.one("SELECT * FROM cameras WHERE id=?", (ident,))
    cameras.restart(camera=record)
    return camera_public(record)


@app.put("/api/cameras/{camera_id}")
def update_camera(camera_id: int, data: CameraUpdate, session=Depends(require_admin)):
    old = storage.one("SELECT * FROM cameras WHERE id=?", (camera_id,))
    if not old:
        raise HTTPException(404, "Camera not found")
    # Do not expose or overwrite existing RTSP credentials unless a new source
    # is explicitly supplied. Safely stop the existing capture before changing.
    try:
        cameras.restart(camera_id=camera_id)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None
    with storage.db() as conn:
        conn.execute(
            """UPDATE cameras SET name=?, zone=?, direction=?, source=?, enabled=?,
                roi_left=?, roi_top=?, roi_width=?, roi_height=? WHERE id=?""",
            (data.name.strip(), data.zone, data.direction, data.source or old["source"],
             int(data.enabled), data.roi_left, data.roi_top,
             data.roi_width, data.roi_height, camera_id),
        )
    updated = storage.one("SELECT * FROM cameras WHERE id=?", (camera_id,))
    cameras.restart(camera=updated)
    return camera_public(updated)


@app.delete("/api/cameras/{camera_id}")
def delete_camera(camera_id: int, session=Depends(require_admin)):
    try:
        cameras.restart(camera_id=camera_id)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None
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
    return Response(content=jpg, media_type="image/jpeg")


@app.get("/api/events")
def list_events(limit: int = 75, session=Depends(require_auth)):
    storage.purge_old_events()
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id ORDER BY events.id DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    )


class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=256)
    role: Literal["ADMIN","OPERATOR","VIEWER"]

class EditUser(BaseModel):
    role: Literal["ADMIN","OPERATOR","VIEWER"]
    active: bool
    password: str | None = Field(default=None, min_length=12, max_length=256)

@app.get("/api/users")
def users(session=Depends(require_admin)):
    return accounts.list_users()

@app.post("/api/users",status_code=201)
def add_user(data: NewUser, session=Depends(require_admin)):
    if data.username.lower() in ("bootstrap","local_pilot"):
        raise HTTPException(422,"Reserved account name")
    try:
        return accounts.create_user(data.username.lower(),data.password,data.role,session[2])
    except sqlite3.IntegrityError:
        raise HTTPException(409,"Username already exists") from None
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from None

@app.put("/api/users/{ident}")
def change_user(ident:int,data:EditUser,session=Depends(require_admin)):
    try:
        return accounts.update_user(ident,data.role,data.active,data.password,session[2])
    except LookupError:
        raise HTTPException(404,"User not found") from None
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from None

@app.get("/api/audit")
def audit_list(limit:int=Query(100,ge=1,le=500),session=Depends(require_admin)):
    return storage.rows("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",(limit,))

def event_filters(
    plate: str = Query("",max_length=16),
    zone: Literal["B1","FRONT"] | None = None,
    direction: Literal["ENTRY","EXIT","UNSPECIFIED"] | None = None,
    decision: Literal["AUTHORIZED","DENIED"] | None = None,
    source_kind: Literal["CAMERA","TEST"] | None = None,
    start: date | None = None, end: date | None = None,
):
    return dict(plate=plate,zone=zone,direction=direction,decision=decision,
                source_kind=source_kind,start=start,end=end)

@app.get("/api/history")
def event_history(filters=Depends(event_filters),limit:int=Query(50,ge=1,le=200),
                  offset:int=Query(0,ge=0),session=Depends(require_auth)):
    storage.purge_old_events()
    try:
        return reports.event_query(**filters,limit=limit,offset=offset)
    except (ValueError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from None

@app.get("/api/history/export.xlsx")
def export_history(filters=Depends(event_filters),session=Depends(require_operator)):
    storage.purge_old_events()
    try:
        result=reports.event_query(**filters,limit=10000,offset=0)
    except (ValueError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from None
    if result["total"]>10000:
        raise HTTPException(422,"Narrow the filters to export at most 10,000 observations")
    content=reports.workbook(result["items"])
    accounts.audit(session[2],"EXPORT","access_history",200)
    return Response(content,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="sander-lpr-events.xlsx"'})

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
        "registered_vehicles": storage.one(
            "SELECT COUNT(*) AS n FROM vehicles WHERE active=1 AND (expires_on IS NULL OR expires_on>=?)",
            (datetime.now(timezone(timedelta(hours=8))).date().isoformat(),),
        )["n"],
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
def preview_decision(data: PreviewInput, session=Depends(require_operator)):
    plate = normalize_plate(data.plate)
    if not is_valid_plate(plate):
        raise HTTPException(422, "Plate does not match supported patterns")
    return {"plate": plate, "zone": data.zone, "decision": storage.decision(plate, data.zone),
            "gate_command_sent": False}


@app.post("/api/recognition/image")
async def recognize_image(
    file: UploadFile = File(...), zone: Literal["B1", "FRONT"] = Form("B1"),
    session=Depends(require_operator),
):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "JPEG, PNG or WebP image required")
    payload = await file.read(6 * 1024 * 1024 + 1)
    if len(payload) > 6 * 1024 * 1024:
        raise HTTPException(413, "Maximum image size is 6 MB")
    if not payload:
        raise HTTPException(422, "Image is empty")
    try:
        frame = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        raise HTTPException(422, "Unable to decode image") from None
    if frame is None:
        raise HTTPException(422, "Unable to decode image")
    if frame.shape[0] * frame.shape[1] > 20_000_000:
        raise HTTPException(413, "Image dimensions are too large")
    try:
        from starlette.concurrency import run_in_threadpool
        matches = await run_in_threadpool(recognizer.recognize, frame)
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
    try:
        storage.one("SELECT 1 AS ready")
    except sqlite3.Error:
        return JSONResponse(status_code=503, content={"service":"sander-lpr","status":"degraded","mode":"OBSERVE_ONLY"})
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
