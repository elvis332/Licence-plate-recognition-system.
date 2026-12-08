"""history API routes."""
from __future__ import annotations

from fastapi import Depends, HTTPException, Response
from ... import evidence

from ... import storage

from ..security import require_auth

from fastapi import APIRouter

router = APIRouter()

@router.get("/api/events")
def list_events(limit: int = 75, session=Depends(require_auth)):
    storage.purge_old_events()
    return [storage.public_event(row) for row in storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id ORDER BY events.id DESC LIMIT ?",
        (max(1, min(limit, 200)),),
    )]



@router.get("/api/events/live")
def live_events(limit: int = 200, session=Depends(require_auth)):
    cutoff = storage.event_retention_cutoff()
    where = " WHERE events.occurred_at>=?" if cutoff is not None else ""
    params = (cutoff,) if cutoff is not None else ()
    return [storage.public_event(row) for row in storage.rows(
        "SELECT events.*, cameras.name AS camera_name FROM events "
        "LEFT JOIN cameras ON events.camera_id=cameras.id" + where +
        " ORDER BY events.id DESC LIMIT ?", (*params, max(1, min(limit, 200))),
    )]


@router.get("/api/events/{event_id}/crop.jpg")
def event_crop(event_id:int,session=Depends(require_auth)):
    row=storage.one("SELECT occurred_at,crop_name FROM events WHERE id=?",(event_id,))
    if not row or not row["crop_name"] or row["occurred_at"]<storage.crop_cutoff():
        raise HTTPException(404,"Evidence unavailable")
    cutoff=storage.event_retention_cutoff()
    if cutoff is not None and row["occurred_at"]<cutoff:
        raise HTTPException(404,"Evidence unavailable")
    try:
        path=evidence.path_for(storage.DB_PATH,row["crop_name"])
        with path.open("rb") as f:
            content=f.read(evidence.MAX_BYTES+1)
        if len(content)>evidence.MAX_BYTES or not content.startswith(b"\xff\xd8"):
            raise ValueError("Invalid evidence")
    except (OSError,ValueError):
        raise HTTPException(404,"Evidence unavailable") from None
    return Response(content,media_type="image/jpeg",headers={"Cache-Control":"no-store"})
