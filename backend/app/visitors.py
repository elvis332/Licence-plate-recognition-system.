"""Temporary visitor authorization and reception queue, observation-only.

Never calls a gate or interprets recognition as actual passage. Durable
permissions and request decisions are committed together with audit records.
"""
from datetime import datetime,timedelta,timezone
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from .recognition import normalize_plate,is_valid_plate

UTC=timezone.utc
KINDS=("GUEST","CUSTOMER","TAXI","DELIVERY","CONTRACTOR")
def now():
    return datetime.now(UTC)
def stamp(at):
    return at.astimezone(UTC).isoformat(timespec="seconds")

def init(conn):
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS visitor_requests(
      id INTEGER PRIMARY KEY AUTOINCREMENT,plate TEXT NOT NULL,
      origin TEXT NOT NULL CHECK(origin IN ('CAMERA','INTERCOM')),
      event_id INTEGER, camera_id INTEGER, created_at TEXT NOT NULL,
      last_seen_at TEXT NOT NULL, expires_at TEXT NOT NULL,
      status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','DENIED','EXPIRED')),
      resolved_by TEXT, resolved_at TEXT, reason TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS visitor_request_plate ON visitor_requests(plate,status,expires_at);
    CREATE TABLE IF NOT EXISTS visitor_permits(
      id INTEGER PRIMARY KEY AUTOINCREMENT,plate TEXT NOT NULL,
      category TEXT NOT NULL CHECK(category IN ('GUEST','CUSTOMER','TAXI','DELIVERY','CONTRACTOR')),
      visitor_name TEXT NOT NULL DEFAULT '',host TEXT NOT NULL, purpose TEXT NOT NULL DEFAULT '',
      vehicle_kind TEXT NOT NULL CHECK(vehicle_kind IN ('CAR','MOTORCYCLE')),
      b1 INTEGER NOT NULL CHECK(b1 IN (0,1)),
      starts_at TEXT NOT NULL, ends_at TEXT NOT NULL, revoked_at TEXT,
      created_by TEXT NOT NULL, created_at TEXT NOT NULL,
      request_id INTEGER UNIQUE REFERENCES visitor_requests(id)
    );
    CREATE INDEX IF NOT EXISTS visitor_permit_lookup ON visitor_permits(plate,starts_at,ends_at,revoked_at);
    CREATE TABLE IF NOT EXISTS visitor_parking(
      vehicle_kind TEXT PRIMARY KEY CHECK(vehicle_kind IN ('CAR','MOTORCYCLE')),
      capacity INTEGER NOT NULL CHECK(capacity>=0 AND capacity<=500)
    );
    INSERT OR IGNORE INTO visitor_parking VALUES('CAR',0),('MOTORCYCLE',0);
    """)
def audit(conn,actor,action,target,code=200):
    conn.execute("INSERT INTO audit_log(actor,action,target,status,occurred_at) VALUES(?,?,?,?,?)",
                 (actor,action,str(target),code,stamp(now())))

def plate_key(value):
    key=normalize_plate(value)
    if not is_valid_plate(key):
        raise ValueError("Invalid plate")
    return key

class Permit(BaseModel):
    plate:str=Field(min_length=5,max_length=16)
    category:Literal["GUEST","CUSTOMER","TAXI","DELIVERY","CONTRACTOR"]="GUEST"
    visitor_name:str=Field(default="",max_length=100)
    host:str=Field(min_length=1,max_length=120)
    purpose:str=Field(default="",max_length=200)
    vehicle_kind:Literal["CAR","MOTORCYCLE"]="CAR"
    b1:bool=False
    starts_at:datetime
    ends_at:datetime
    @model_validator(mode="after")
    def validate_window(self):
        if not self.host.strip() or self.starts_at.utcoffset() is None or self.ends_at.utcoffset() is None:
            raise ValueError("Host and timezone-aware visit times required")
        if not timedelta(seconds=0)<self.ends_at-self.starts_at<=timedelta(days=30):
            raise ValueError("Visit duration must be positive and at most 30 days")
        if self.category in ("TAXI","DELIVERY") and self.b1:
            raise ValueError("Taxi and delivery permits are front only")
        plate_key(self.plate)
        return self

class Approval(BaseModel):
    category:Literal["GUEST","CUSTOMER","TAXI","DELIVERY","CONTRACTOR"]="TAXI"
    visitor_name:str=Field(default="",max_length=100)
    host:str=Field(min_length=1,max_length=120)
    purpose:str=Field(default="",max_length=200)
    vehicle_kind:Literal["CAR","MOTORCYCLE"]="CAR"
    b1:bool=False
    minutes:int=Field(default=15,ge=5,le=480)

def active_permit(conn,plate,at):
    t=stamp(at)
    return conn.execute("""SELECT * FROM visitor_permits WHERE plate=? AND revoked_at IS NULL
      AND starts_at<=? AND ends_at>? ORDER BY id DESC LIMIT 1""",(plate,t,t)).fetchone()

def eligibility(conn,plate,zone,at):
    permit=active_permit(conn,plate,at)
    if permit is None:
        return "DENIED",None
    if zone=="FRONT":
        return "AUTHORIZED",permit["id"]
    if zone!="B1" or not permit["b1"]:
        return "DENIED",permit["id"]
    # B1 is monitored as one legacy zone; evaluate the granted vehicle type's
    # schedule only. This is not evidence that the physical lane is correct.
    from .lane_policy import WorkSchedule,mode
    lane="B1_CAR" if permit["vehicle_kind"]=="CAR" else "B1_MOTO"
    row=conn.execute("SELECT settings FROM lane_schedules WHERE lane_id=?",(lane,)).fetchone()
    cfg=WorkSchedule.model_validate_json(row[0]) if row else WorkSchedule()
    state=mode(lane,cfg,at)
    return ("AUTHORIZED" if state=="WORK_HOURS_OPEN" else "UNVERIFIED" if state=="NOT_CONFIGURED" else "DENIED"),permit["id"]

def expire_requests(conn,at):
    conn.execute("UPDATE visitor_requests SET status='EXPIRED' WHERE status='PENDING' AND expires_at<=?",(stamp(at),))

def pending_request(conn,plate,origin,event_id=None,camera_id=None,at=None):
    at=at or now()
    plate=plate_key(plate)
    expire_requests(conn,at)
    # Existing permanent registration always wins, even if revoked/expired.
    if conn.execute("SELECT id FROM vehicles WHERE plate=?",(plate,)).fetchone() or active_permit(conn,plate,at):
        return None
    row=conn.execute("SELECT * FROM visitor_requests WHERE plate=? AND status='PENDING' ORDER BY id DESC LIMIT 1",(plate,)).fetchone()
    if row:
        # Refresh evidence from confirmed camera observations only; never renew expiry indefinitely.
        if origin=="CAMERA":
            conn.execute("UPDATE visitor_requests SET last_seen_at=?,event_id=?,camera_id=? WHERE id=?",
                         (stamp(at),event_id,camera_id,row["id"]))
        return row["id"]
    # A rejected request needs a new intercom verification, not automatic requeue.
    if origin=="CAMERA" and conn.execute("""SELECT id FROM visitor_requests WHERE plate=? AND status='DENIED'
      AND resolved_at>? LIMIT 1""",(plate,stamp(at-timedelta(minutes=10)))).fetchone():
        return None
    return conn.execute("""INSERT INTO visitor_requests(plate,origin,event_id,camera_id,created_at,last_seen_at,expires_at,status)
        VALUES(?,?,?,?,?,?,?,'PENDING')""",(plate,origin,event_id,camera_id,stamp(at),stamp(at),stamp(at+timedelta(minutes=2 if origin=="CAMERA" else 5)))).lastrowid

def create_permit(conn,data,actor,request_id=None,at=None):
    at=at or now()
    plate=plate_key(data.plate)
    if data.ends_at<=at:
        raise ValueError("Visit already ended")
    if conn.execute("SELECT id FROM vehicles WHERE plate=?",(plate,)).fetchone():
        raise ValueError("Plate belongs to permanent registry; review that record")
    start,end=stamp(data.starts_at),stamp(data.ends_at)
    if conn.execute("""SELECT id FROM visitor_permits WHERE plate=? AND revoked_at IS NULL
      AND starts_at<? AND ends_at>? LIMIT 1""",(plate,end,start)).fetchone():
        raise ValueError("Overlapping permit exists; revoke it before replacement")
    if data.b1:
        cap=conn.execute("SELECT capacity FROM visitor_parking WHERE vehicle_kind=?",(data.vehicle_kind,)).fetchone()[0]
        reserved=conn.execute("""SELECT COUNT(*) FROM visitor_permits WHERE vehicle_kind=? AND b1=1
          AND revoked_at IS NULL AND starts_at<? AND ends_at>?""",(data.vehicle_kind,end,start)).fetchone()[0]
        if reserved>=cap:
            raise ValueError("No configured visitor parking allocation available")
    ident=conn.execute("""INSERT INTO visitor_permits(plate,category,visitor_name,host,purpose,vehicle_kind,b1,starts_at,ends_at,created_by,created_at,request_id)
      VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(plate,data.category,data.visitor_name.strip(),data.host.strip(),data.purpose.strip(),data.vehicle_kind,int(data.b1),start,end,actor,stamp(at),request_id)).lastrowid
    audit(conn,actor,"VISITOR_PERMIT_CREATE",ident,201)
    return ident
