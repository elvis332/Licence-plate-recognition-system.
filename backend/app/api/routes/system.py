"""system API routes."""
from __future__ import annotations
from datetime import date, datetime, timedelta, timezone

import sqlite3

from fastapi import Depends,HTTPException
from fastapi.responses import JSONResponse

from ... import storage

from ..runtime import cameras, recognizer
from ..security import require_auth,require_admin
from ...diagnostics import camera_diagnostics

from fastapi import APIRouter

router = APIRouter()

@router.get("/api/overview")
def overview(session=Depends(require_auth)):
    storage.purge_old_events()
    since = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(timespec="seconds")
    stats = storage.one(
        "SELECT COUNT(*) AS total, "
        "SUM(CASE WHEN decision='AUTHORIZED' THEN 1 ELSE 0 END) AS authorized, "
        "SUM(CASE WHEN decision='DENIED' THEN 1 ELSE 0 END) AS denied "
        "FROM events WHERE occurred_at>=? AND source_kind='CAMERA'", (since,),
    )
    health = camera_diagnostics(storage.rows("SELECT id,name,zone,enabled FROM cameras ORDER BY id"),cameras.info)
    ocr = recognizer.status() if callable(getattr(recognizer,"status",None)) else {"installed":recognizer.available(),"status":recognizer.last_status,"last_inference_at":recognizer.last_inference_at}
    return {
        "mode": "OBSERVE_ONLY",
        "diagnostics": health,
        "registered_vehicles": storage.one(
            "SELECT COUNT(*) AS n FROM vehicles WHERE active=1 AND (expires_on IS NULL OR expires_on>=?)",
            (datetime.now(timezone(timedelta(hours=8))).date().isoformat(),),
        )["n"],
        "cameras": health["enabled"],
        "healthy_cameras": health["video_healthy"],
        "events_24h": stats["total"] or 0,
        "authorized_24h": stats["authorized"] or 0,
        "denied_24h": stats["denied"] or 0,
        "ocr_installed": ocr["installed"],
        "ocr_status": ocr["status"] if ocr["installed"] or ocr["status"]=="SERVICE_UNAVAILABLE" else "NOT_INSTALLED",
        "ocr_last_inference_at": ocr["last_inference_at"],
    }

@router.get("/api/access-points")
def access_points(session=Depends(require_auth)):
    # Valen's stated inventory, pending physical site confirmation.
    from .lane_policy import schedule
    from ...lane_policy import mode
    now=datetime.now(timezone.utc)
    return [
        {"zone":"FRONT","name":"Front entrance barrier","equipment":"SITE_UNVERIFIED","integration":"NOT_CONNECTED","control_enabled":False,"schedule_mode":mode("FRONT",schedule("FRONT"),now)},
        {"zone":"B1_CAR","name":"B1 car rolling shutter","equipment":"SITE_UNVERIFIED","integration":"NOT_CONNECTED","control_enabled":False,"schedule_mode":mode("B1_CAR",schedule("B1_CAR"),now)},
        {"zone":"B1_MOTO","name":"B1 motorcycle rolling shutter","equipment":"SITE_UNVERIFIED","integration":"NOT_CONNECTED","control_enabled":False,"schedule_mode":mode("B1_MOTO",schedule("B1_MOTO"),now)},
    ]


@router.get("/api/health")
def health():
    try:
        storage.one("SELECT id FROM users LIMIT 1")
    except sqlite3.Error:
        return JSONResponse(status_code=503, content={"service":"sander-lpr","status":"degraded","mode":"OBSERVE_ONLY"})
    return {"service": "sander-lpr", "status": "ok", "mode": "OBSERVE_ONLY"}


@router.get("/api/alarms")
def alarms(session=Depends(require_auth)):
    return storage.rows("SELECT * FROM operational_alerts ORDER BY CASE WHEN cleared_at IS NULL THEN 0 ELSE 1 END,id DESC LIMIT 200")

@router.post("/api/alarms/{ident}/ack")
def acknowledge(ident:int,session=Depends(require_admin)):
    from ... import accounts,operational_alarms
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT id FROM operational_alerts WHERE id=? AND cleared_at IS NULL AND acknowledged_at IS NULL",(ident,)).fetchone()
        if not row:raise HTTPException(409,"Alarm unavailable or already acknowledged")
        conn.execute("UPDATE operational_alerts SET acknowledged_by=?,acknowledged_at=? WHERE id=?",(session[2],operational_alarms.stamp(),ident))
        accounts.audit(session[2],"ALARM_ACK",str(ident),200,conn)
    return {"acknowledged":True}
