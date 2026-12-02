"""Pure hypothetical gate policy; no I/O, hardware drivers, or live recognition hooks."""
from datetime import datetime, timedelta, timezone
from typing import Literal
from pydantic import BaseModel, Field, model_validator

Zone=Literal["B1","FRONT"]
Layout=Literal["UNCONFIGURED","MAIN_OUTSIDE","MAIN_INSIDE","BARRIER_ONLY"]
State=Literal["UNKNOWN","OPEN","CLOSED","MOVING","FAULT"]
TAIPEI=timezone(timedelta(hours=8))

class Policy(BaseModel):
    layout: Layout="UNCONFIGURED"
    opening: str=Field(default="07:00",pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    closing: str=Field(default="19:00",pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")
    weekdays: list[int]=Field(default_factory=lambda:[0,1,2,3,4],max_length=7)
    exceptions: dict[str,Literal["NORMAL","RESTRICTED"]]=Field(default_factory=dict,max_length=366)
    additional_credential: bool=True
    after_passage: Literal["REVIEW_CLOSURE","KEEP_OPEN"]="REVIEW_CLOSURE"

    @model_validator(mode="after")
    def validate_schedule(self):
        if self.opening>=self.closing:
            raise ValueError("Normal opening period must begin and end on the same day")
        if any(d not in range(7) for d in self.weekdays) or len(set(self.weekdays))!=len(self.weekdays):
            raise ValueError("Invalid weekdays")
        for key in self.exceptions:
            if datetime.strptime(key,"%Y-%m-%d").date().isoformat()!=key:
                raise ValueError("Invalid exception date")
        return self

class Scenario(BaseModel):
    at: datetime
    direction: Literal["ENTRY","EXIT"]
    position: Literal["OUTSIDE","INSIDE","BETWEEN","UNKNOWN"]="UNKNOWN"
    main_state: State="UNKNOWN"
    barrier_state: State="UNKNOWN"
    position_verified: bool=False
    safety_ready: bool=False
    conflicting_request: bool=False
    additional_credential_verified: bool=False
    intent: Literal["PASSAGE","CLOSURE_REVIEW"]="PASSAGE"

    @model_validator(mode="after")
    def aware(self):
        if self.at.tzinfo is None or self.at.utcoffset() is None:
            raise ValueError("Scenario timestamp requires a timezone")
        return self

def evaluate(policy, scenario, eligible, main_access, closure_review):
    local=scenario.at.astimezone(TAIPEI)
    day=local.date().isoformat()
    normal_day=policy.exceptions.get(day, "NORMAL" if local.weekday() in policy.weekdays else "RESTRICTED")=="NORMAL"
    normal=normal_day and policy.opening<=local.strftime("%H:%M")<policy.closing
    mode="NORMAL" if normal else "RESTRICTED"
    def result(decision,reason,order=(),closure="NONE"):
        return {"simulation_only":True,"gate_command_sent":False,"control_enabled":False,
                "mode":mode,"decision":decision,"reason":reason,"conceptual_order":list(order),
                "closure_policy":closure,"emergency_egress_independent":True}
    if policy.layout=="UNCONFIGURED":
        return result("HOLD","LAYOUT_UNCONFIGURED")
    if not eligible:
        return result("DENIED","VEHICLE_NOT_ELIGIBLE")
    if scenario.conflicting_request or not scenario.safety_ready or not scenario.position_verified:
        return result("HOLD","EVIDENCE_OR_CONFLICT")
    if scenario.position!=("OUTSIDE" if scenario.direction=="ENTRY" else "INSIDE"):
        return result("HOLD","POSITION_MISMATCH")
    has_main=policy.layout!="BARRIER_ONLY"
    if scenario.barrier_state not in ("OPEN","CLOSED") or (has_main and scenario.main_state not in ("OPEN","CLOSED")):
        return result("HOLD","STATE_UNCERTAIN")
    if scenario.intent=="CLOSURE_REVIEW":
        if not has_main or not closure_review or not main_access:
            return result("DENIED","CLOSURE_PRIVILEGE_REQUIRED")
        if policy.additional_credential and not scenario.additional_credential_verified:
            return result("HOLD","ADDITIONAL_CREDENTIAL_REQUIRED")
        return result("REVIEW","CLOSURE_REQUIRES_INDEPENDENT_CONTROLLER",closure="MANUAL_SAFETY_REVIEW")
    # Restricted hours and a closed main gate require the separately granted privilege.
    privileged_required=has_main and (not normal or scenario.main_state=="CLOSED")
    if privileged_required and not main_access:
        return result("DENIED","MAIN_PRIVILEGE_REQUIRED")
    if privileged_required and policy.additional_credential and not scenario.additional_credential_verified:
        return result("HOLD","ADDITIONAL_CREDENTIAL_REQUIRED")
    if not has_main or scenario.main_state=="OPEN":
        return result("ELIGIBLE","BARRIER_ONLY",("BARRIER",))
    order=("MAIN","BARRIER") if policy.layout=="MAIN_OUTSIDE" else ("BARRIER","MAIN")
    if scenario.direction=="EXIT":
        order=tuple(reversed(order))
    return result("ELIGIBLE","PRIVILEGED_PASSAGE",order,policy.after_passage)
