"""SQL-backed API factory for observation-only EMS integration.

No header, cookie, local account or caller-supplied user ID is trusted here.
An approved EMS adapter must be injected by the host. Until then all requests
are rejected. This router is deliberately not mounted by the SQLite bench.
"""
from dataclasses import dataclass
from typing import Literal, Protocol
from datetime import date
import hmac
from fastapi import APIRouter, Depends, HTTPException, Request, Response, Query
from pydantic import BaseModel, Field, model_validator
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
    zones:Literal["B1","FRONT","BOTH"]="BOTH"
    active:bool=True
    restricted_access:bool=False
    expires_on:date|None=None

class CameraInput(BaseModel):
    zone:Literal["FRONT","B1_CAR","B1_MOTO"]
    name:str=Field(min_length=1,max_length=100)
    source_secret_ref:str|None=Field(default=None,min_length=1,max_length=256,pattern=r"^[A-Za-z0-9_.-]+$")
    direction:Literal["ENTRY","EXIT","UNSPECIFIED"]="UNSPECIFIED"
    enabled:bool=False
    roi_left:int=Field(default=0,ge=0,le=90)
    roi_top:int=Field(default=0,ge=0,le=90)
    roi_width:int=Field(default=100,ge=10,le=100)
    roi_height:int=Field(default=100,ge=10,le=100)
    @model_validator(mode="after")
    def bounds(self):
        if self.roi_left+self.roi_width>100 or self.roi_top+self.roi_height>100:
            raise ValueError("ROI must fit frame")
        return self

class RoleInput(BaseModel):
    role:Literal["QUERY","ADMIN"]|None

def build_router(repo,identity_provider=None,evidence_reader=None,recognition_client=None):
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
        return {"authenticated":True,"username":ctx[0].user_id,"role":ctx[1],"csrf":ctx[0].csrf,"mode":"OBSERVE_ONLY","local_no_auth":False,"backend":"SQL_SERVER"}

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
        return invoke(repo.event_history,ctx[0].user_id,{},min(200,max(1,limit)),0)["items"]

    def history_filters(plate:str=Query("",max_length=16),zone:Literal["FRONT","B1","B1_CAR","B1_MOTO"]|None=None,
                        direction:Literal["ENTRY","EXIT","UNSPECIFIED"]|None=None,
                        decision:Literal["AUTHORIZED","DENIED","UNVERIFIED"]|None=None,
                        source_kind:Literal["CAMERA","TEST"]|None=None,start:date|None=None,end:date|None=None):
        return dict(plate=plate,zone=zone,direction=direction,decision=decision,source_kind=source_kind,start=start,end=end)

    @router.get("/history")
    @router.get("/history/live")
    def history(filters=Depends(history_filters),limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),ctx=Depends(identity)):
        return invoke(repo.event_history,ctx[0].user_id,filters,limit,offset)

    @router.get("/history/export.xlsx")
    def export(filters=Depends(history_filters),ctx=Depends(identity)):
        result=invoke(repo.event_history,ctx[0].user_id,filters,10001,0)
        if result["total"]>10000:
            raise HTTPException(422,"Narrow filters to at most 10,000 records")
        content=reports.workbook(result["items"])
        invoke(repo.audit_export,ctx[0].user_id)
        return Response(content,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition":'attachment; filename="sander-lpr-events.xlsx"',"Cache-Control":"no-store"})

    @router.get("/events/{event_id}/crop.jpg")
    def crop(event_id:int,ctx=Depends(identity)):
        name=invoke(repo.evidence_name,ctx[0].user_id,event_id)
        if not name or evidence_reader is None:
            raise HTTPException(404,"Evidence unavailable")
        try:
            content=evidence_reader(name)
            if not isinstance(content,bytes) or len(content)>512*1024 or not content.startswith(b"\xff\xd8"):
                raise ValueError("Invalid crop")
        except (OSError,ValueError):
            raise HTTPException(404,"Evidence unavailable") from None
        return Response(content,media_type="image/jpeg",headers={"Cache-Control":"no-store"})

    def camera_records(actor):
        records=invoke(repo.cameras,actor)
        for record in records:
            status=recognition_client.info(record["id"]) if recognition_client else {"status":"OFFLINE","last_error_code":"RECOGNITION_SERVICE_UNAVAILABLE"}
            record.update(status)
            record["source_label"]="Configured secret reference"
        return records

    @router.get("/cameras")
    def cameras(ctx=Depends(identity)):
        return camera_records(ctx[0].user_id)

    @router.get("/cameras/{ident}/frame.jpg")
    def frame(ident:int,ctx=Depends(identity)):
        if not any(c["id"]==ident and c["enabled"] for c in invoke(repo.cameras,ctx[0].user_id)):
            raise HTTPException(404,"Enabled camera not found")
        content=recognition_client.jpeg(ident) if recognition_client else None
        if not content:raise HTTPException(503,"Live preview unavailable")
        return Response(content,media_type="image/jpeg",headers={"Cache-Control":"no-store"})

    @router.get("/overview")
    def overview(ctx=Depends(identity)):
        from .diagnostics import camera_diagnostics
        rows=camera_records(ctx[0].user_id)
        by_id={c["id"]:c for c in rows}
        health=camera_diagnostics(rows,by_id.__getitem__)
        status=recognition_client.engine_status() if recognition_client else {"installed":False,"status":"SERVICE_UNAVAILABLE","last_inference_at":None}
        return {**invoke(repo.overview_counts,ctx[0].user_id),"mode":"OBSERVE_ONLY","diagnostics":health,
                "cameras":health["enabled"],"healthy_cameras":health["video_healthy"],
                "ocr_installed":status["installed"],"ocr_status":status["status"],"ocr_last_inference_at":status.get("last_inference_at")}

    @router.get("/access-points")
    def access_points(ctx=Depends(identity)):
        return [{"zone":l["id"],"equipment":"SITE_UNVERIFIED","integration":"NOT_CONNECTED","control_enabled":False,"schedule_mode":l["mode"]}
                for l in schedules(ctx)["lanes"]]


    @router.post("/cameras",status_code=201)
    def create_camera(data:CameraInput,ctx=Depends(admin)):
        return invoke(repo.save_camera,ctx[0].user_id,data.model_dump())

    @router.put("/cameras/{camera_id}")
    def update_camera(camera_id:int,data:CameraInput,ctx=Depends(admin)):
        return invoke(repo.save_camera,ctx[0].user_id,data.model_dump(),camera_id)

    @router.delete("/cameras/{camera_id}")
    def disable_camera(camera_id:int,ctx=Depends(admin)):
        invoke(repo.disable_camera,ctx[0].user_id,camera_id)
        return {"disabled":True}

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

    from .visitors import Permit,Approval
    from .api.routes.visitors import Intercom,Denial,Capacity
    @router.get("/visitors")
    def visitor_dashboard(ctx=Depends(admin)):
        return invoke(repo.visitor_dashboard,ctx[0].user_id)

    @router.get("/visitors/pending-count")
    def visitor_count(ctx=Depends(admin)):
        d=invoke(repo.visitor_dashboard,ctx[0].user_id)
        return {"pending":sum(r["effective_status"]=="PENDING" for r in d["requests"])}

    @router.post("/visitors/intercom",status_code=201)
    def visitor_intercom(data:Intercom,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"intercom",data.model_dump())

    @router.post("/visitors/permits",status_code=201)
    def visitor_permit(data:Permit,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"create",data.model_dump())

    @router.post("/visitors/requests/{ident}/approve")
    def visitor_approve(ident:int,data:Approval,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"approve",data.model_dump(),ident)

    @router.post("/visitors/requests/{ident}/deny")
    def visitor_deny(ident:int,data:Denial,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"deny",data.model_dump(),ident)

    @router.post("/visitors/permits/{ident}/revoke")
    def visitor_revoke(ident:int,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"revoke",None,ident)

    @router.put("/visitors/parking/{kind}")
    def visitor_capacity(kind:Literal["CAR","MOTORCYCLE"],data:Capacity,ctx=Depends(admin)):
        return invoke(repo.visitor_change,ctx[0].user_id,"capacity",data.model_dump(),kind)

    class RetentionInput(BaseModel):
        event_days:int|None=Field(default=None,ge=1,le=36500)
        crop_days:int=Field(default=180,ge=1,le=36500)

    @router.get("/retention")
    def retention(ctx=Depends(admin)):
        return invoke(repo.retention,ctx[0].user_id)

    @router.put("/retention")
    def update_retention(data:RetentionInput,ctx=Depends(admin)):
        invoke(repo.save_retention,ctx[0].user_id,data.event_days,data.crop_days)
        return {"saved":True}

    @router.get("/alarms")
    def alarms(ctx=Depends(identity)):
        return invoke(repo.alarms,ctx[0].user_id)

    @router.post("/alarms/{ident}/ack")
    def ack_alarm(ident:int,ctx=Depends(admin)):
        invoke(repo.acknowledge_alarm,ctx[0].user_id,ident)
        return {"acknowledged":True}

    return router
