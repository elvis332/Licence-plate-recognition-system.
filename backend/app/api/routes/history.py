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
    cutoff = storage.event_retention_cutoff()
    where = " WHERE events.occurred_at>=?" if cutoff is not None else ""
    params = (cutoff,) if cutoff is not None else ()
    return storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id" + where +
        " ORDER BY events.id DESC LIMIT ?", (*params, max(1, min(limit, 200))),
    )
