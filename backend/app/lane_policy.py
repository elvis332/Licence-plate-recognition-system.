"""Schedule evaluation for the three specified access points; never controls equipment."""
from datetime import datetime, time, timezone, timedelta, date
from typing import Literal
from pydantic import BaseModel, Field, model_validator

TAIPEI = timezone(timedelta(hours=8))
Lane = Literal["FRONT","B1_CAR","B1_MOTO"]
BASEMENT = ("B1_CAR","B1_MOTO")
LANES = ("FRONT",*BASEMENT)

class WorkSchedule(BaseModel):
    enabled: bool = False
    opening: time = time(7)
    closing: time = time(19)
    weekdays: list[int] = Field(default_factory=lambda:[0,1,2,3,4],max_length=7)
    exceptions: dict[date,Literal["OPEN","RESTRICTED"]] = Field(default_factory=dict,max_length=366)

    @model_validator(mode="after")
    def valid(self):
        if self.opening.tzinfo is not None or self.closing.tzinfo is not None or self.opening>=self.closing:
            raise ValueError("Specify a same-day local opening and closing time")
        if any(d not in range(7) for d in self.weekdays) or len(set(self.weekdays))!=len(self.weekdays):
            raise ValueError("Use unique weekday numbers 0 to 6")
        if self.enabled and not self.weekdays:
            raise ValueError("Enabled schedule needs operating days")
        return self

def mode(lane: Lane, schedule: WorkSchedule, at: datetime) -> str:
    if at.tzinfo is None or at.utcoffset() is None:
        raise ValueError("Timestamp must include timezone")
    if lane=="FRONT":
        return "CONTROLLED"
    if lane not in BASEMENT:
        raise ValueError("Unknown lane")
    if not schedule.enabled:
        return "NOT_CONFIGURED"
    local=at.astimezone(TAIPEI)
    override=schedule.exceptions.get(local.date())
    if override=="RESTRICTED":
        return "RESTRICTED"
    if (override=="OPEN" or local.weekday() in schedule.weekdays) and schedule.opening<=local.time()<schedule.closing:
        return "WORK_HOURS_OPEN"
    return "RESTRICTED"

def eligibility(lane, schedule, at, vehicle):
    state=mode(lane,schedule,at)
    if state=="NOT_CONFIGURED":
        return "UNVERIFIED"
    day=at.astimezone(TAIPEI).date().isoformat()
    if not vehicle or not vehicle["active"] or (vehicle.get("expires_on") and str(vehicle["expires_on"])<day):
        return "DENIED"
    zone="FRONT" if lane=="FRONT" else "B1"
    if vehicle.get("zones","BOTH") not in (zone,"BOTH"):
        return "DENIED"
    if lane in BASEMENT:
        expected="CAR" if lane=="B1_CAR" else "MOTORCYCLE"
        if vehicle.get("vehicle_kind")!=expected:
            return "DENIED"
        if state=="RESTRICTED" and not vehicle.get("restricted_access"):
            return "DENIED"
    return "AUTHORIZED"
