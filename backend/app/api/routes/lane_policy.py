"""Administrator schedules and explicitly hypothetical eligibility evaluation."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from ... import storage, accounts
from ...lane_policy import Lane, LANES, BASEMENT, WorkSchedule, mode, eligibility
from ..security import require_auth, require_admin

router=APIRouter(prefix="/api/lane-policy")

def schedule(lane):
    row=storage.one("SELECT settings FROM lane_schedules WHERE lane_id=?",(lane,))
    return WorkSchedule.model_validate_json(row["settings"]) if row else WorkSchedule()

@router.get("")
def list_schedules(session=Depends(require_auth)):
    now=datetime.now(timezone.utc)
    return {"observation_only":True,"control_enabled":False,
            "lanes":[{"id":lane,"mode":mode(lane,schedule(lane),now),
                      "schedule":schedule(lane).model_dump(mode="json") if lane in BASEMENT else None}
                     for lane in LANES]}

@router.put("/{lane}")
def update_schedule(lane:Lane,data:WorkSchedule,session=Depends(require_admin)):
    if lane=="FRONT":
        raise HTTPException(422,"Front entrance remains controlled all day")
    with storage.db() as conn:
        conn.execute("INSERT INTO lane_schedules(lane_id,settings) VALUES(?,?) ON CONFLICT(lane_id) DO UPDATE SET settings=excluded.settings",(lane,data.model_dump_json()))
        accounts.audit(session[2],"LANE_SCHEDULE_UPDATE",lane,200,conn)
    return {"saved":True,"control_enabled":False}

class Evaluation(BaseModel):
    vehicle_id:int
    lane:Lane
    at:datetime

@router.post("/evaluate")
def evaluate(data:Evaluation,session=Depends(require_admin)):
    vehicle=storage.one("SELECT * FROM vehicles WHERE id=?",(data.vehicle_id,))
    try:
        return {"decision":eligibility(data.lane,schedule(data.lane),data.at,vehicle),
                "mode":mode(data.lane,schedule(data.lane),data.at),
                "simulation_only":True,"gate_command_sent":False}
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None
