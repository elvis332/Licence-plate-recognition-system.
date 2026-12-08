"""SQL Server visitor workflow; all mutations serialized in SanderLPR only."""
from datetime import timedelta
from . import visitors as v
from .lane_policy import mode

class VisitorRepository:
    def _visitor_lock(self,cur):
        # Serialize visitor allocation, approval and recognition updates.
        r=cur.execute("DECLARE @r int; EXEC @r=sys.sp_getapplock @Resource='LPR_VISITORS',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=3000; SELECT @r").fetchone()
        if not r or r[0]<0: raise RuntimeError("Visitor transaction unavailable")

    def _active_visitor(self,cur,plate,at):
        return self._record(cur.execute("""SELECT TOP 1 id,vehicle_kind,b1 FROM dbo.visitor_permits
          WHERE plate=? AND revoked_at IS NULL AND starts_at<=? AND ends_at>? ORDER BY id DESC""",plate,v.stamp(at),v.stamp(at)))

    def _visitor_eligibility(self,cur,plate,lane,cfg,at):
        permit=self._active_visitor(cur,plate,at)
        if not permit:return "DENIED",None
        if lane=="FRONT":return "AUTHORIZED",permit["id"]
        if not permit["b1"] or permit["vehicle_kind"]!=("CAR" if lane=="B1_CAR" else "MOTORCYCLE"):
            return "DENIED",permit["id"]
        state=mode(lane,cfg,at)
        return ("AUTHORIZED" if state=="WORK_HOURS_OPEN" else "UNVERIFIED" if state=="NOT_CONFIGURED" else "DENIED"),permit["id"]

    def _request(self,cur,plate,origin,at,event_id=None,camera_id=None):
        plate=v.plate_key(plate)
        stamp=v.stamp(at)
        cur.execute("UPDATE dbo.visitor_requests SET status='EXPIRED' WHERE status='PENDING' AND expires_at<=?",stamp)
        if cur.execute("SELECT id FROM dbo.vehicles WHERE plate=?",plate).fetchone() or self._active_visitor(cur,plate,at):
            return None
        row=cur.execute("SELECT TOP 1 id FROM dbo.visitor_requests WHERE plate=? AND status='PENDING' ORDER BY id DESC",plate).fetchone()
        if row:
            if origin=="CAMERA":
                cur.execute("UPDATE dbo.visitor_requests SET last_seen_at=?,event_id=?,camera_id=? WHERE id=?",stamp,event_id,camera_id,row[0])
            return int(row[0])
        if origin=="CAMERA" and cur.execute("SELECT TOP 1 id FROM dbo.visitor_requests WHERE plate=? AND status='DENIED' AND resolved_at>?",plate,v.stamp(at-timedelta(minutes=10))).fetchone():
            return None
        return int(cur.execute("""INSERT dbo.visitor_requests(plate,origin,event_id,camera_id,created_at,last_seen_at,expires_at,status)
          OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,'PENDING')""",plate,origin,event_id,camera_id,stamp,stamp,v.stamp(at+timedelta(minutes=2 if origin=="CAMERA" else 5))).fetchone()[0])

    def _create_visitor(self,cur,actor,data,at,request_id=None):
        data=v.Permit.model_validate(data)
        plate=v.plate_key(data.plate)
        start,end=v.stamp(data.starts_at),v.stamp(data.ends_at)
        if data.ends_at<=at:raise ValueError("Visit already ended")
        if cur.execute("SELECT id FROM dbo.vehicles WITH (HOLDLOCK) WHERE plate=?",plate).fetchone():
            raise ValueError("Permanent registration takes precedence")
        if cur.execute("SELECT TOP 1 id FROM dbo.visitor_permits WHERE plate=? AND revoked_at IS NULL AND starts_at<? AND ends_at>?",plate,end,start).fetchone():
            raise ValueError("Overlapping permit")
        if data.b1:
            cap=cur.execute("SELECT capacity FROM dbo.visitor_parking WHERE vehicle_kind=?",data.vehicle_kind).fetchone()[0]
            n=cur.execute("SELECT COUNT(*) FROM dbo.visitor_permits WHERE vehicle_kind=? AND b1=1 AND revoked_at IS NULL AND starts_at<? AND ends_at>?",data.vehicle_kind,end,start).fetchone()[0]
            if n>=cap:raise ValueError("No configured parking allocation")
        ident=int(cur.execute("""INSERT dbo.visitor_permits(plate,category,visitor_name,host,purpose,vehicle_kind,b1,starts_at,ends_at,created_by,created_at,request_id)
            OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",plate,data.category,data.visitor_name.strip(),data.host.strip(),data.purpose.strip(),data.vehicle_kind,data.b1,start,end,actor,v.stamp(at),request_id).fetchone()[0])
        self._audit(cur,actor,"VISITOR_PERMIT_CREATE",ident)
        return ident

    def visitor_dashboard(self,actor):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            at=v.stamp(v.now())
            requests=self._records(cur.execute("""SELECT TOP 200 id,plate,origin,event_id,camera_id,
              CONVERT(varchar(40),created_at,127) AS created_at,CONVERT(varchar(40),expires_at,127) AS expires_at,
              status,resolved_by,reason,CASE WHEN status='PENDING' AND expires_at<=? THEN 'EXPIRED' ELSE status END AS effective_status
              FROM dbo.visitor_requests ORDER BY id DESC""",at))
            permits=self._records(cur.execute("""SELECT TOP 200 id,plate,category,visitor_name,host,purpose,vehicle_kind,b1,
              CONVERT(varchar(40),starts_at,127) AS starts_at,CONVERT(varchar(40),ends_at,127) AS ends_at,
              CONVERT(varchar(40),revoked_at,127) AS revoked_at FROM dbo.visitor_permits ORDER BY id DESC"""))
            parking=self._records(cur.execute("""SELECT p.vehicle_kind,p.capacity,(SELECT COUNT(*) FROM dbo.visitor_permits v
              WHERE v.vehicle_kind=p.vehicle_kind AND b1=1 AND revoked_at IS NULL AND starts_at<=? AND ends_at>?) AS active_allocations FROM dbo.visitor_parking p""",at,at))
            return dict(requests=requests,permits=permits,parking=parking,now=at,control_enabled=False)

    def visitor_change(self,actor,action,data=None,ident=None):
        with self.transaction() as cur:
            self._visitor_lock(cur)
            self._require_admin(cur,actor)
            at=v.now()
            stamp=v.stamp(at)
            if action=="intercom":
                rid=self._request(cur,data["plate"],"INTERCOM",at)
                if rid is None:raise ValueError("Plate already registered or permitted")
                self._audit(cur,actor,"VISITOR_INTERCOM_REQUEST",rid)
                return {"id":rid,"control_enabled":False}
            if action=="create":
                return {"id":self._create_visitor(cur,actor,data,at),"control_enabled":False}
            if action in ("approve","deny"):
                row=self._record(cur.execute("SELECT plate,status,CASE WHEN expires_at>? THEN 1 ELSE 0 END AS valid FROM dbo.visitor_requests WHERE id=?",stamp,ident))
                if not row or row["status"]!="PENDING" or not row["valid"]:raise ValueError("Request expired or resolved")
                if action=="approve":
                    approval=v.Approval.model_validate(data)
                    permit=v.Permit(**approval.model_dump(exclude={"minutes"}),plate=row["plate"],starts_at=at,ends_at=at+timedelta(minutes=approval.minutes))
                    pid=self._create_visitor(cur,actor,permit,at,ident)
                    cur.execute("UPDATE dbo.visitor_requests SET status='APPROVED',resolved_by=?,resolved_at=? WHERE id=?",actor,stamp,ident)
                    self._audit(cur,actor,"VISITOR_REQUEST_APPROVE",ident)
                    return {"permit_id":pid,"control_enabled":False,"fresh_recognition_required":True}
                reason=data["reason"].strip()
                if not reason or len(reason)>200:raise ValueError("Denial reason required")
                cur.execute("UPDATE dbo.visitor_requests SET status='DENIED',resolved_by=?,resolved_at=?,reason=? WHERE id=?",actor,stamp,reason,ident)
                self._audit(cur,actor,"VISITOR_REQUEST_DENY",ident)
                return {"denied":True}
            if action=="revoke":
                if cur.execute("UPDATE dbo.visitor_permits SET revoked_at=? WHERE id=? AND revoked_at IS NULL",stamp,ident).rowcount!=1:raise ValueError("Permit unavailable")
                self._audit(cur,actor,"VISITOR_PERMIT_REVOKE",ident)
                return {"revoked":True}
            if action=="capacity":
                if ident not in ("CAR","MOTORCYCLE") or type(data["capacity"]) is not int or not 0<=data["capacity"]<=500:raise ValueError("Invalid capacity")
                cur.execute("UPDATE dbo.visitor_parking SET capacity=? WHERE vehicle_kind=?",data["capacity"],ident)
                self._audit(cur,actor,"VISITOR_CAPACITY_UPDATE",ident)
                return {"saved":True}
            raise ValueError("Invalid visitor action")
