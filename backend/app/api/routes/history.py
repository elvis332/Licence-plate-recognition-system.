"""history API routes."""
from __future__ import annotations

from fastapi import Depends

from ... import storage

from ..security import require_auth

from fastapi import APIRouter

router = APIRouter()

@router.get("/api/events")
def list_events(limit: int = 75, session=Depends(require_auth)):
    storage.purge_old_events()
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id ORDER BY events.id DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    )



@router.get("/api/events/live")
def live_events(limit: int = 200, session=Depends(require_auth)):
    import os
    from datetime import datetime, timedelta, timezone
    retention = max(1, min(int(os.getenv("LPR_RETENTION_DAYS", "30")), 365))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=retention)).isoformat(timespec="seconds")
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id WHERE events.occurred_at>=? "
        "ORDER BY events.id DESC LIMIT ?", (cutoff, max(1, min(limit, 200))),
    )
