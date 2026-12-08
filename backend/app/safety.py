"""Fail-closed, simulated opening-readiness policy. No controller integration.

All inputs must be supplied by trusted, independently verified sources in any
future hardware integration. This module never dispatches a physical command.
"""
from typing import Literal
from pydantic import BaseModel,Field
import math

class Evidence(BaseModel):
    mode:Literal["OBSERVE_ONLY","MAINTENANCE","SIMULATED_AUTO"]="OBSERVE_ONLY"
    exact_plate:bool=False
    authorized:bool=False
    frame_age_seconds:float|None=Field(default=None,ge=0,allow_inf_nan=False)
    absolute_freshness_verified:bool=False
    presence_confirmed:bool=False
    direction_confirmed:bool=False
    database_committed:bool=False
    controller_online:bool=False
    feedback_fresh:bool=False
    safety_interlocks_ready:bool=False
    prior_request_pending:bool=True
    passage_completed:bool=False
    recovery_verified:bool=False
    required_storage_available:bool=False

def assess(e:Evidence):
    conditions={
        "MODE_NOT_AUTO":e.mode=="SIMULATED_AUTO",
        "PLATE_UNCONFIRMED":e.exact_plate,
        "NOT_AUTHORIZED":e.authorized,
        "FRESHNESS_UNVERIFIED":e.absolute_freshness_verified,
        "RESULT_EXPIRED":e.frame_age_seconds is not None and math.isfinite(e.frame_age_seconds) and e.frame_age_seconds<=1.,
        "PRESENCE_UNVERIFIED":e.presence_confirmed,
        "DIRECTION_UNVERIFIED":e.direction_confirmed,
        "DATABASE_NOT_COMMITTED":e.database_committed,
        "CONTROLLER_UNAVAILABLE":e.controller_online,
        "FEEDBACK_STALE":e.feedback_fresh,
        "INTERLOCKS_NOT_READY":e.safety_interlocks_ready,
        "REQUEST_ALREADY_PENDING":not e.prior_request_pending,
        "PASSAGE_ALREADY_COMPLETED":not e.passage_completed,
        "RECOVERY_NOT_VERIFIED":e.recovery_verified,
        "STORAGE_UNAVAILABLE":e.required_storage_available,
    }
    reasons=[code for code,ok in conditions.items() if not ok]
    return {"simulation_only":True,"control_enabled":False,"command_sent":False,
            "simulated_request_permitted":not reasons,"blocked_reasons":reasons}
