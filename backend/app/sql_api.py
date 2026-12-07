"""SQL-backed API factory for observation-only EMS integration.

No header, cookie, local account or caller-supplied user ID is trusted here.
An approved EMS adapter must be injected by the host. Until then all requests
are rejected. This router is deliberately not mounted by the SQLite bench.
"""
from dataclasses import dataclass
from typing import Literal, Protocol
from datetime import date
import hmac
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from .lane_policy import WorkSchedule
from . import reports

@dataclass(frozen=True)
class VerifiedIdentity:
    user_id: str
    csrf: str

class IdentityProvider(Protocol):
    def verify(self,request:Request) -> VerifiedIdentity | None: ...
    def user_exists(self,user_id:str) -> bool: ...

class UnconfiguredIdentityProvider:
    def verify(self,request):
        return None
    def user_exists(self,user_id):
        return False

class VehicleInput(BaseModel):
    plate:str=Field(min_length=5,max_length=16)
    owner:str=Field(min_length=1,max_length=200)
    owner_kind:Literal["EMPLOYEE","CUSTOMER"]
    vehicle_kind:Literal["CAR","MOTORCYCLE"]
    active:bool=True
    restricted_access:bool=False
    expires_on:date|None=None

class RoleInput(BaseModel):
    role:Literal["QUERY","ADMIN"]|None

def build_router(repo,identity_provider=None):
    provider=identity_provider or UnconfiguredIdentityProvider()
    router=APIRouter(prefix="/api")

    def identity(request:Request):
        try:
            principal=provider.verify(request)
        except Exception:
            raise HTTPException(503,"EMS identity service unavailable") from None
        if not isinstance(principal,VerifiedIdentity) or not principal.user_id or len(principal.user_id)>128:
            raise HTTPException(401,"Valid EMS session required")
        try:
            role=repo.role(principal.user_id)
        except Exception:
            raise HTTPException(503,"LPR permission service unavailable") from None
        if role not in ("QUERY","ADMIN"):
            raise HTTPException(403,"LPR permission required")
        if request.method not in ("GET","HEAD","OPTIONS"):
            supplied=request.headers.get("x-csrf-token","")
            if not principal.csrf or not supplied or not hmac.compare_digest(supplied,principal.csrf):
                raise HTTPException(403,"Invalid CSRF token")
        return principal,role

    def admin(ctx=Depends(identity)):
        if ctx[1]!="ADMIN":
            raise HTTPException(403,"LPR administrator required")
        return ctx

    def invoke(fn,*args):
        try:
            return fn(*args)
        except PermissionError:
            raise HTTPException(403,"LPR permission required") from None
        except LookupError:
            raise HTTPException(404,"Record not found") from None
        except ValueError:
            raise HTTPException(422,"Invalid LPR request") from None
        except Exception:
            raise HTTPException(503,"LPR database operation failed") from None

    @router.get("/me")
    def me(ctx=Depends(identity)):
        return {"authenticated":True,"username":ctx[0].user_id,"role":ctx[1],"csrf":ctx[0].csrf,"mode":"OBSERVE_ONLY","local_no_auth":False}

    @router.get("/vehicles")
    def vehicles(ctx=Depends(identity)):
        return invoke(repo.vehicles,ctx[0].user_id)

    @router.post("/vehicles",status_code=201)
    def create(data:VehicleInput,ctx=Depends(admin)):
        return invoke(repo.save_vehicle,ctx[0].user_id,data.model_dump())

    @router.put("/vehicles/{vehicle_id}")
    def update(vehicle_id:int,data:VehicleInput,ctx=Depends(admin)):
        return invoke(repo.save_vehicle,ctx[0].user_id,data.model_dump(),vehicle_id)

    @router.delete("/vehicles/{vehicle_id}")
    def deactivate(vehicle_id:int,ctx=Depends(admin)):
        invoke(repo.deactivate_vehicle,ctx[0].user_id,vehicle_id)
        return {"deactivated":True}

    @router.get("/events/live")
    @router.get("/events")
    def recent_events(limit:int=200,ctx=Depends(identity)):
        return invoke(repo.recent_events,ctx[0].user_id,limit)

    @router.get("/lane-policy")
    def schedules(ctx=Depends(identity)):
        from .lane_policy import LANES,BASEMENT,mode
        from datetime import datetime,timezone
        configured={r["lane_id"]:WorkSchedule.model_validate_json(r["settings"]) for r in invoke(repo.list_schedules,ctx[0].user_id)}
        now=datetime.now(timezone.utc)
        return {"observation_only":True,"control_enabled":False,"lanes":[
            {"id":lane,"mode":mode(lane,configured.get(lane,WorkSchedule()),now),
             "schedule":configured.get(lane,WorkSchedule()).model_dump(mode="json") if lane in BASEMENT else None}
            for lane in LANES]}

    @router.put("/lane-policy/{lane}")
    def save_schedule(lane:Literal["B1_CAR","B1_MOTO"],data:WorkSchedule,ctx=Depends(admin)):
        invoke(repo.save_schedule,ctx[0].user_id,lane,data)
        return {"saved":True,"control_enabled":False}

    @router.get("/permissions")
    def permissions(ctx=Depends(admin)):
        return invoke(repo.list_permissions,ctx[0].user_id)

    @router.put("/permissions/{user_id}")
    def permission(user_id:str,data:RoleInput,ctx=Depends(admin)):
        if not user_id or len(user_id)>128:
            raise HTTPException(422,"Invalid EMS identity")
        # Allow revocation even when the EMS account has been removed.
        if data.role is not None:
            try:
                exists=provider.user_exists(user_id)
            except Exception:
                raise HTTPException(503,"EMS directory unavailable") from None
            if not exists:
                raise HTTPException(404,"EMS user not found")
        invoke(repo.assign_role,ctx[0].user_id,user_id,data.role)
        return {"saved":True}

    @router.get("/audit")
    def audit(limit:int=100,ctx=Depends(admin)):
        return invoke(repo.audit_history,ctx[0].user_id,limit)

    return router
