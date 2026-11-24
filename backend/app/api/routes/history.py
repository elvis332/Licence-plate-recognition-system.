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

