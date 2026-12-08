"""Authenticated reception workflow; no physical control endpoints."""
from datetime import timedelta
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field,ValidationError
from ... import storage,visitors as v
from ..security import require_operator,require_admin

router=APIRouter(prefix="/api/visitors")
class Intercom(BaseModel):
    plate:str=Field(min_length=5,max_length=16)
class Denial(BaseModel):
    reason:str=Field(min_length=1,max_length=200)
class Capacity(BaseModel):
    capacity:int=Field(ge=0,le=500)
def require_parking(session,b1):
    if b1 and session[3]!="ADMIN":
        raise HTTPException(403,"Administrator approval required for B1 parking")

@router.get("/pending-count")
def pending_count(session=Depends(require_operator)):
    row=storage.one("SELECT COUNT(*) AS n FROM visitor_requests WHERE status='PENDING' AND expires_at>?",(v.stamp(v.now()),))
    return {"pending":row["n"]}

@router.get("")
def dashboard(session=Depends(require_operator)):
    at=v.now()
    with storage.db() as conn:
        # Treat elapsed requests as expired even before the next write.
        requests=[dict(r) for r in conn.execute("""SELECT *,CASE WHEN status='PENDING' AND expires_at<=? THEN 'EXPIRED' ELSE status END AS effective_status
          FROM visitor_requests ORDER BY id DESC LIMIT 200""",(v.stamp(at),))]
        permits=[dict(r) for r in conn.execute("SELECT * FROM visitor_permits ORDER BY id DESC LIMIT 200")]
        parking=[]
        for row in conn.execute("SELECT * FROM visitor_parking"):
            count=conn.execute("""SELECT COUNT(*) FROM visitor_permits WHERE vehicle_kind=? AND b1=1
              AND revoked_at IS NULL AND starts_at<=? AND ends_at>?""",(row["vehicle_kind"],v.stamp(at),v.stamp(at))).fetchone()[0]
            parking.append({**dict(row),"active_allocations":count})
    return {"requests":requests,"permits":permits,"parking":parking,"now":v.stamp(at),"control_enabled":False}

@router.post("/intercom",status_code=201)
def intercom(data:Intercom,session=Depends(require_operator)):
    try: plate=v.plate_key(data.plate)
    except ValueError as e: raise HTTPException(422,str(e)) from None
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        ident=v.pending_request(conn,plate,"INTERCOM")
        if ident is None: raise HTTPException(409,"Plate already registered or has active permission")
        v.audit(conn,session[2],"VISITOR_INTERCOM_REQUEST",ident,201)
    return {"id":ident,"control_enabled":False}

@router.post("/permits",status_code=201)
def preregister(data:v.Permit,session=Depends(require_operator)):
    require_parking(session,data.b1)
    try:
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            ident=v.create_permit(conn,data,session[2])
    except ValueError as e: raise HTTPException(422,str(e)) from None
    return {"id":ident,"control_enabled":False}

@router.post("/requests/{ident}/approve")
def approve(ident:int,data:v.Approval,session=Depends(require_operator)):
    require_parking(session,data.b1)
    at=v.now()
    try:
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row=conn.execute("SELECT * FROM visitor_requests WHERE id=?",(ident,)).fetchone()
            if not row: raise HTTPException(404,"Request not found")
            if row["status"]!="PENDING" or row["expires_at"]<=v.stamp(at):
                raise HTTPException(409,"Request expired or already resolved")
            permit=v.Permit(**data.model_dump(exclude={"minutes"}),plate=row["plate"],starts_at=at,ends_at=at+timedelta(minutes=data.minutes))
            pid=v.create_permit(conn,permit,session[2],ident,at)
            conn.execute("UPDATE visitor_requests SET status='APPROVED',resolved_by=?,resolved_at=? WHERE id=?",(session[2],v.stamp(at),ident))
            v.audit(conn,session[2],"VISITOR_REQUEST_APPROVE",ident)
    except ValidationError: raise HTTPException(422,"Invalid visit permission") from None
    except ValueError as e: raise HTTPException(422,str(e)) from None
    return {"permit_id":pid,"control_enabled":False,"fresh_recognition_required":True}

@router.post("/requests/{ident}/deny")
def deny(ident:int,data:Denial,session=Depends(require_operator)):
    if not data.reason.strip(): raise HTTPException(422,"Denial reason required")
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("""UPDATE visitor_requests SET status='DENIED',resolved_by=?,resolved_at=?,reason=?
          WHERE id=? AND status='PENDING' AND expires_at>?""",(session[2],v.stamp(v.now()),data.reason.strip(),ident,v.stamp(v.now()))).rowcount!=1:
            raise HTTPException(409,"Request expired or already resolved")
        v.audit(conn,session[2],"VISITOR_REQUEST_DENY",ident)
    return {"denied":True}

@router.post("/permits/{ident}/revoke")
def revoke(ident:int,session=Depends(require_operator)):
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        row=conn.execute("SELECT * FROM visitor_permits WHERE id=?",(ident,)).fetchone()
        if not row: raise HTTPException(404,"Permit not found")
        require_parking(session,bool(row["b1"]))
        if row["revoked_at"]: raise HTTPException(409,"Already revoked")
        conn.execute("UPDATE visitor_permits SET revoked_at=? WHERE id=?",(v.stamp(v.now()),ident))
        v.audit(conn,session[2],"VISITOR_PERMIT_REVOKE",ident)
    return {"revoked":True}

@router.put("/parking/{kind}")
def capacity(kind:Literal["CAR","MOTORCYCLE"],data:Capacity,session=Depends(require_admin)):
    with storage.db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE visitor_parking SET capacity=? WHERE vehicle_kind=?",(data.capacity,kind))
        v.audit(conn,session[2],"VISITOR_CAPACITY_UPDATE",kind)
    return {"saved":True}
