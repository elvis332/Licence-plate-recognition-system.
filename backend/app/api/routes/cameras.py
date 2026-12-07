"""cameras API routes."""
from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, HTTPException, Response

from pydantic import BaseModel, Field, field_validator, model_validator
from ... import storage

from ..runtime import cameras
from ..security import require_auth, require_admin

from fastapi import APIRouter

router = APIRouter()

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

@router.get("/api/cameras")
def list_cameras(session=Depends(require_auth)):
    return [camera_public(row) for row in storage.rows("SELECT * FROM cameras ORDER BY zone,id")]

@router.post("/api/cameras", status_code=201)
def create_camera(data: CameraInput, session=Depends(require_admin)):
    ident = storage.execute(
        """INSERT INTO cameras(name,zone,direction,source,enabled,created_at,
                               roi_left,roi_top,roi_width,roi_height)
           VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (data.name.strip(), data.zone, data.direction, data.source, int(data.enabled),
         storage.utcnow(), data.roi_left, data.roi_top, data.roi_width, data.roi_height),
    )
    record = storage.one("SELECT * FROM cameras WHERE id=?", (ident,))
    try:
        cameras.restart(camera=record)
    except RuntimeError:
        # Configuration is already saved; report the worker state, not a false rollback.
        return {**camera_public(record),"worker_update_pending":True}
    return camera_public(record)

@router.put("/api/cameras/{camera_id}")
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
    try:
        cameras.restart(camera=updated)
    except RuntimeError:
        return {**camera_public(updated),"worker_update_pending":True}
    return camera_public(updated)

@router.delete("/api/cameras/{camera_id}")
def delete_camera(camera_id: int, session=Depends(require_admin)):
    try:
        cameras.restart(camera_id=camera_id)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from None
    with storage.db() as conn:
        if not conn.execute("DELETE FROM cameras WHERE id=?", (camera_id,)).rowcount:
            raise HTTPException(404, "Camera not found")
    return {"deleted": True}

@router.get("/api/cameras/{camera_id}/frame.jpg")
def camera_frame(camera_id: int, session=Depends(require_auth)):
    if not storage.one("SELECT id FROM cameras WHERE id=?", (camera_id,)):
        raise HTTPException(404, "Camera not found")
    jpg = cameras.jpeg(camera_id)
    if not jpg:
        raise HTTPException(503, "Camera frame not available")
    return Response(content=jpg, media_type="image/jpeg",headers={"Cache-Control":"no-store"})

