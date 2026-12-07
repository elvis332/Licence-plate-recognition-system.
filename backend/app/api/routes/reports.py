"""reports API routes."""
from __future__ import annotations
from datetime import date
from typing import Literal

from fastapi import Depends, HTTPException, Query, Response

from ... import storage, accounts, reports

from ..security import require_auth, require_operator

from fastapi import APIRouter

router = APIRouter()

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

@router.get("/api/history")
def event_history(filters=Depends(event_filters),limit:int=Query(50,ge=1,le=200),
                  offset:int=Query(0,ge=0),session=Depends(require_auth)):
    storage.purge_old_events()
    try:
        return reports.event_query(**filters,limit=limit,offset=offset)
    except (ValueError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from None

@router.get("/api/history/export.xlsx")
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


@router.get("/api/history/live")
def live_history(filters=Depends(event_filters),limit:int=Query(50,ge=1,le=200),
                 offset:int=Query(0,ge=0),session=Depends(require_auth)):
    import os
    from datetime import datetime, timedelta, timezone
    retention=max(1,min(int(os.getenv("LPR_RETENTION_DAYS","30")),365))
    cutoff=(datetime.now(timezone.utc)-timedelta(days=retention)).isoformat(timespec="seconds")
    try:
        return reports.event_query(**filters,limit=limit,offset=offset,retention_cutoff=cutoff)
    except (ValueError,OverflowError) as exc:
        raise HTTPException(422,str(exc)) from None
