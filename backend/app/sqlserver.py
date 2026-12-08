"""Explicit SQL Server persistence boundary for IT integration; no EMS writes.

This repository is not selected by the bench API. It provides parameterized
production data operations against the reviewed SanderLPR schema. EMS session
validation and the API wiring are separate integration requirements.
"""
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta, date, time
import math
import os
import json
import uuid
from .recognition import normalize_plate,is_valid_plate
from .lane_policy import WorkSchedule, eligibility


from .sql_visitors import VisitorRepository

class SQLServerRepository(VisitorRepository):
    def __init__(self, connect=None):
        self._connect = connect or self._environment_connection

    @staticmethod
    def _environment_connection():
        import pyodbc
        config=os.environ.get("LPR_SQLSERVER_CONNECTION_STRING")
        if not config:
            raise RuntimeError("LPR SQL Server connection is not configured")
        try:
            return pyodbc.connect(config,timeout=5,autocommit=False)
        except pyodbc.Error:
            raise RuntimeError("LPR SQL Server connection failed") from None

    @contextmanager
    def transaction(self):
        conn=self._connect()
        try:
            cur=conn.cursor()
            if cur.execute("SELECT DB_NAME()").fetchone()[0] != "SanderLPR":
                raise RuntimeError("Refusing connection outside SanderLPR")
            cur.execute("SET XACT_ABORT ON")
            yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _record(cur):
        row=cur.fetchone()
        return dict(zip([c[0] for c in cur.description],row)) if row is not None else None

    @staticmethod
    def _records(cur):
        cols=[c[0] for c in cur.description]
        return [dict(zip(cols,row)) for row in cur.fetchall()]

    @staticmethod
    def _audit(cur,actor,action,target):
        cur.execute("INSERT dbo.audit_log(actor_ems_user_id,action,target) VALUES(?,?,?)",actor,action,str(target))

    @staticmethod
    def _require_admin(cur, actor):
        row=cur.execute("SELECT role FROM dbo.lpr_permissions WITH (UPDLOCK,HOLDLOCK) WHERE ems_user_id=?",actor).fetchone()
        if not row or row[0]!="ADMIN":
            raise PermissionError("LPR administrator permission required")

    def readiness(self):
        with self.transaction() as cur:
            version=cur.execute("SELECT MAX(version) FROM dbo.schema_migrations").fetchone()[0]
            return {"schema_version":int(version or 0),"ready":bool(version and version>=5)}

    def role(self, verified_ems_user_id):
        # Callers must first verify the current EMS identity/session.
        with self.transaction() as cur:
            row=cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",verified_ems_user_id).fetchone()
            return row[0] if row else None

    VEHICLE_COLUMNS = ("id,plate,owner,owner_kind,vehicle_kind,restricted_access,active,expires_on,zones,"
                       "CONVERT(varchar(40),created_at,127) AS created_at,"
                       "CONVERT(varchar(40),updated_at,127) AS updated_at")

    def vehicles(self, verified_ems_user_id):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",verified_ems_user_id).fetchone():
                raise PermissionError("LPR permission required")
            return self._records(cur.execute("SELECT "+self.VEHICLE_COLUMNS+" FROM dbo.vehicles ORDER BY plate"))

    def save_vehicle(self,actor,vehicle,vehicle_id=None):
        plate=normalize_plate(vehicle["plate"])
        owner=vehicle["owner"].strip()
        owner_kind=vehicle["owner_kind"]
        vehicle_kind=vehicle["vehicle_kind"]
        active=vehicle.get("active",True)
        restricted=vehicle.get("restricted_access",False)
        expires=vehicle.get("expires_on")
        if not is_valid_plate(plate) or not 1<=len(owner)<=200 or owner_kind not in ("EMPLOYEE","CUSTOMER") or vehicle_kind not in ("CAR","MOTORCYCLE"):
            raise ValueError("Invalid vehicle")
        if type(active) is not bool or type(restricted) is not bool:
            raise ValueError("Invalid vehicle flags")
        if expires is not None:
            expires=date.fromisoformat(str(expires))
        zones=vehicle.get("zones","BOTH")
        if zones not in ("B1","FRONT","BOTH"):raise ValueError("Invalid access scope")
        values=(plate,owner,owner_kind,vehicle_kind,active,restricted,expires,zones)
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if vehicle_id is None:
                row=cur.execute("INSERT dbo.vehicles(plate,owner,owner_kind,vehicle_kind,active,restricted_access,expires_on,zones) OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,?)",*values).fetchone()
                vehicle_id=int(row[0])
                action="VEHICLE_CREATE"
            else:
                changed=cur.execute("UPDATE dbo.vehicles SET plate=?,owner=?,owner_kind=?,vehicle_kind=?,active=?,restricted_access=?,expires_on=?,zones=?,updated_at=SYSDATETIMEOFFSET() WHERE id=?",*values,vehicle_id).rowcount
                if changed!=1:
                    raise LookupError("Vehicle not found")
                action="VEHICLE_UPDATE"
            self._audit(cur,actor,action,vehicle_id)
            return self._record(cur.execute("SELECT "+self.VEHICLE_COLUMNS+" FROM dbo.vehicles WHERE id=?",vehicle_id))

    def deactivate_vehicle(self,actor,vehicle_id):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if cur.execute("UPDATE dbo.vehicles SET active=0,restricted_access=0,updated_at=SYSDATETIMEOFFSET() WHERE id=?",vehicle_id).rowcount!=1:
                raise LookupError("Vehicle not found")
            self._audit(cur,actor,"VEHICLE_DEACTIVATE",vehicle_id)

    def assign_role(self,actor,verified_target_ems_id,role):
        if role not in ("QUERY","ADMIN",None) or actor==verified_target_ems_id:
            raise ValueError("Invalid permission change")
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if role is None:
                cur.execute("DELETE dbo.lpr_permissions WHERE ems_user_id=?",verified_target_ems_id)
            else:
                updated=cur.execute("UPDATE dbo.lpr_permissions WITH (UPDLOCK,HOLDLOCK) SET role=?,assigned_by=?,assigned_at=SYSDATETIMEOFFSET() WHERE ems_user_id=?",role,actor,verified_target_ems_id).rowcount
                if not updated:
                    cur.execute("INSERT dbo.lpr_permissions(ems_user_id,role,assigned_by) VALUES(?,?,?)",verified_target_ems_id,role,actor)
            self._audit(cur,actor,"LPR_ROLE_CHANGE",verified_target_ems_id)

    def save_schedule(self,actor,lane,schedule):
        if lane not in ("B1_CAR","B1_MOTO"):
            raise ValueError("Only B1 schedules are configurable")
        cfg=WorkSchedule.model_validate(schedule).model_dump_json()
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            changed=cur.execute("UPDATE dbo.lane_schedules WITH (UPDLOCK,HOLDLOCK) SET settings=? WHERE lane_id=?",cfg,lane).rowcount
            if not changed:
                cur.execute("INSERT dbo.lane_schedules(lane_id,settings) VALUES(?,?)",lane,cfg)
            self._audit(cur,actor,"LANE_SCHEDULE_UPDATE",lane)

    def record_observation(self,observation_id,camera_id,plate,confidence,occurred_at,crop_name=None,*,expected_lane=None,expected_direction=None):
        """Idempotent exact-match observation; caller owns private crop storage."""
        obs=str(uuid.UUID(str(observation_id)))
        plate=normalize_plate(plate)
        if not is_valid_plate(plate) or not math.isfinite(confidence) or not 0<=confidence<=1 or occurred_at.utcoffset() is None:
            raise ValueError("Invalid observation")
        if crop_name is not None:
            from .evidence import NAME
            if not NAME.fullmatch(crop_name):
                raise ValueError("Invalid crop reference")
        when=occurred_at.astimezone(timezone.utc)
        with self.transaction() as cur:
            self._visitor_lock(cur)
            prior=self._record(cur.execute("SELECT id,camera_id,plate,decision,visitor_permit_id FROM dbo.events WITH (UPDLOCK,HOLDLOCK) WHERE observation_id=?",obs))
            if prior:
                if prior["camera_id"]!=camera_id or prior["plate"]!=plate:
                    raise ValueError("Observation identifier conflict")
                return prior
            cam=self._record(cur.execute("SELECT access_point_id,direction,enabled FROM dbo.cameras WITH (HOLDLOCK) WHERE id=?",camera_id))
            if not cam or not cam["enabled"]:
                raise ValueError("Camera unavailable")
            lane=cam["access_point_id"]
            if expected_lane is not None and lane!=expected_lane or expected_direction is not None and cam["direction"]!=expected_direction:
                raise ValueError("Camera configuration changed; discard old observation")
            schedule=self._record(cur.execute("SELECT settings FROM dbo.lane_schedules WITH (HOLDLOCK) WHERE lane_id=?",lane))
            cfg=WorkSchedule.model_validate_json(schedule["settings"]) if schedule else WorkSchedule()
            vehicle=self._record(cur.execute("SELECT active,expires_on,vehicle_kind,restricted_access,zones FROM dbo.vehicles WITH (HOLDLOCK) WHERE plate=?",plate))
            # SQL schema uses lane restrictions, not the legacy bench zone field.
            decision,permit_id=(eligibility(lane,cfg,when,vehicle),None) if vehicle else self._visitor_eligibility(cur,plate,lane,cfg,when)
            days=cur.execute("SELECT crop_days FROM dbo.retention_settings WHERE id=1").fetchone()[0]
            expiry=(when+timedelta(days=days)).isoformat() if crop_name else None
            ident=cur.execute("""INSERT dbo.events(observation_id,camera_id,plate,direction,decision,confidence,occurred_at,crop_relative_path,crop_expires_at,crop_status,visitor_permit_id,lane_id)
                OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                obs,camera_id,plate,cam["direction"],decision,round(float(confidence),4),when.isoformat(),crop_name,expiry,"SAVED" if crop_name else "MISSING",permit_id,lane).fetchone()[0]
            if lane=="FRONT" and cam["direction"]=="ENTRY" and not vehicle and not permit_id and confidence>=.80 and abs((datetime.now(timezone.utc)-when).total_seconds())<=15:
                self._request(cur,plate,"CAMERA",datetime.now(timezone.utc),int(ident),camera_id)
            return {"id":int(ident),"camera_id":camera_id,"plate":plate,"decision":decision,"visitor_permit_id":permit_id}

    def recent_events(self,verified_ems_user_id,limit=200):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",verified_ems_user_id).fetchone():
                raise PermissionError("LPR permission required")
            # Explicit output fields prevent private filesystem reference disclosure.
            return self._records(cur.execute("""SELECT TOP (?) id,camera_id,plate,direction,decision,confidence,
                CONVERT(varchar(40),occurred_at,127) AS occurred_at,crop_status
                FROM dbo.events ORDER BY id DESC""",max(1,min(int(limit),200))))

    def list_schedules(self,actor):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            return self._records(cur.execute("SELECT lane_id,settings FROM dbo.lane_schedules ORDER BY lane_id"))

    def list_permissions(self,actor):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            return self._records(cur.execute("SELECT ems_user_id,role,assigned_by,CONVERT(varchar(40),assigned_at,127) AS assigned_at FROM dbo.lpr_permissions ORDER BY ems_user_id"))

    def audit_history(self,actor,limit=100):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            return self._records(cur.execute("SELECT TOP (?) id,actor_ems_user_id,action,target,CONVERT(varchar(40),occurred_at,127) AS occurred_at FROM dbo.audit_log ORDER BY id DESC",max(1,min(int(limit),200))))

    def event_history(self,actor,filters=None,limit=50,offset=0):
        filters=filters or {}
        limit=max(1,min(int(limit),10001))
        offset=max(0,int(offset))
        clauses=["(r.event_days IS NULL OR e.occurred_at>=DATEADD(day,-r.event_days,SYSDATETIMEOFFSET()))"]
        args=[]
        if filters.get("source_kind")=="TEST":clauses.append("1=0")
        plate=filters.get("plate")
        if plate:
            normalized=normalize_plate(plate)
            if not normalized:
                raise ValueError("Invalid plate search")
            clauses.append("e.plate LIKE ?")
            args.append("%"+normalized+"%")
        for key,column,allowed in (
            ("zone","e.lane_id",("FRONT","B1","B1_CAR","B1_MOTO")),
            ("direction","e.direction",("ENTRY","EXIT","UNSPECIFIED")),
            ("decision","e.decision",("AUTHORIZED","DENIED","UNVERIFIED")),
        ):
            value=filters.get(key)
            if value:
                if value not in allowed:
                    raise ValueError("Invalid filter")
                if key=="zone" and value=="B1":
                    clauses.append("e.lane_id IN ('B1_CAR','B1_MOTO')")
                else:
                    clauses.append(column+"=?")
                    args.append(value)
        start,end=filters.get("start"),filters.get("end")
        if start and end and start>end:
            raise ValueError("Invalid date interval")
        local=timezone(timedelta(hours=8))
        if start:
            clauses.append("e.occurred_at>=?")
            args.append(datetime.combine(start,time.min,local).isoformat())
        if end:
            if end==date.max:
                raise ValueError("Invalid end date")
            clauses.append("e.occurred_at<?")
            args.append(datetime.combine(end+timedelta(days=1),time.min,local).isoformat())
        source=(" FROM dbo.events e JOIN dbo.cameras c ON c.id=e.camera_id "
                "CROSS JOIN dbo.retention_settings r WHERE r.id=1 AND "+" AND ".join(clauses))
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            total=cur.execute("SELECT COUNT_BIG(*)"+source,*args).fetchone()[0]
            items=self._records(cur.execute("""SELECT e.id,e.camera_id,e.plate,e.direction,e.decision,e.confidence,
                CONVERT(varchar(40),e.occurred_at,127) AS occurred_at,COALESCE(e.lane_id,'UNVERIFIED') AS zone,
                c.name AS camera_name,'CAMERA' AS source_kind,e.crop_status,
                CAST(CASE WHEN e.crop_relative_path IS NOT NULL AND e.crop_expires_at>SYSDATETIMEOFFSET()
                THEN 1 ELSE 0 END AS bit) AS has_crop"""+source+
                " ORDER BY e.id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",*args,offset,limit))
            return {"items":items,"total":int(total),"limit":limit,"offset":offset}

    def evidence_name(self,actor,event_id):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            row=cur.execute("""SELECT e.crop_relative_path FROM dbo.events e
                CROSS JOIN dbo.retention_settings r WHERE r.id=1 AND e.id=?
                AND e.crop_expires_at>SYSDATETIMEOFFSET()
                AND (r.event_days IS NULL OR e.occurred_at>=DATEADD(day,-r.event_days,SYSDATETIMEOFFSET()))""",event_id).fetchone()
            return row[0] if row else None

    def audit_export(self,actor):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            self._audit(cur,actor,"EXPORT","access_history")

    def cameras(self,actor):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            return self._records(cur.execute("""SELECT id,access_point_id AS zone,name,direction,enabled,
                roi_left,roi_top,roi_width,roi_height FROM dbo.cameras ORDER BY id"""))

    def save_camera(self,actor,data,ident=None):
        lane=data["zone"]
        name=data["name"].strip()
        ref=(data.get("source_secret_ref") or "").strip()
        if lane not in ("FRONT","B1_CAR","B1_MOTO") or not name or (ident is None and not ref) or "://" in ref or "@" in ref:
            raise ValueError("Invalid camera or secret reference")
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if ident is not None and not ref:
                old=cur.execute("SELECT source_secret_ref FROM dbo.cameras WHERE id=?",ident).fetchone()
                if not old:raise LookupError("Camera not found")
                ref=old[0]
            values=(lane,name,ref,data["direction"],data["enabled"],data["roi_left"],data["roi_top"],data["roi_width"],data["roi_height"])
            if ident is None:
                ident=cur.execute("""INSERT dbo.cameras(access_point_id,name,source_secret_ref,direction,enabled,roi_left,roi_top,roi_width,roi_height)
                    OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,?,?)""",*values).fetchone()[0]
                action="CAMERA_CREATE"
            else:
                if cur.execute("""UPDATE dbo.cameras SET access_point_id=?,name=?,source_secret_ref=?,direction=?,enabled=?,
                    roi_left=?,roi_top=?,roi_width=?,roi_height=? WHERE id=?""",*values,ident).rowcount!=1:
                    raise LookupError("Camera not found")
                action="CAMERA_UPDATE"
            self._audit(cur,actor,action,ident)
            return {"id":int(ident),"configuration_saved":True,"control_enabled":False}

    def disable_camera(self,actor,ident):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if cur.execute("UPDATE dbo.cameras SET enabled=0 WHERE id=?",ident).rowcount!=1:
                raise LookupError("Camera not found")
            self._audit(cur,actor,"CAMERA_DISABLE",ident)

    def recognition_config(self):
        """Internal recognition service only. Never expose source references via user API."""
        with self.transaction() as cur:
            return self._records(cur.execute("""SELECT id,access_point_id AS zone,name,direction,enabled,source_secret_ref,
                roi_left,roi_top,roi_width,roi_height FROM dbo.cameras WHERE enabled=1 ORDER BY id"""))

    def visitor_permit_token(self,plate):
        from .visitors import now
        with self.transaction() as cur:
            if cur.execute("SELECT id FROM dbo.vehicles WHERE plate=?",plate).fetchone():
                return None
            row=self._active_visitor(cur,plate,now())
            return row["id"] if row else None

    def retention(self,actor):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            return self._record(cur.execute("SELECT event_days,crop_days FROM dbo.retention_settings WHERE id=1"))

    def save_retention(self,actor,event_days,crop_days):
        if (event_days is not None and not 1<=event_days<=36500) or not 1<=crop_days<=36500:
            raise ValueError("Invalid retention")
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            cur.execute("UPDATE dbo.retention_settings SET event_days=?,crop_days=? WHERE id=1",event_days,crop_days)
            cur.execute("UPDATE dbo.events SET crop_expires_at=DATEADD(day,?,occurred_at) WHERE crop_relative_path IS NOT NULL",crop_days)
            self._audit(cur,actor,"RETENTION_UPDATE","settings")

    def purge_retention(self,remove_crop,batch=200):
        """Internal maintenance, bounded. Files deleted first so failed DB commit can retry safely."""
        with self.transaction() as cur:
            rows=self._records(cur.execute("""SELECT TOP (?) e.id,e.crop_relative_path FROM dbo.events e WITH (UPDLOCK,ROWLOCK)
              CROSS JOIN dbo.retention_settings r WHERE r.id=1 AND e.crop_relative_path IS NOT NULL
              AND (e.crop_expires_at<=SYSDATETIMEOFFSET() OR
                (r.event_days IS NOT NULL AND e.occurred_at<DATEADD(day,-r.event_days,SYSDATETIMEOFFSET())))
              ORDER BY e.id""",max(1,min(batch,500))))
            for row in rows:
                remove_crop(row["crop_relative_path"])
                cur.execute("UPDATE dbo.events SET crop_relative_path=NULL,crop_status='EXPIRED' WHERE id=?",row["id"])
            cur.execute("""DELETE TOP (?) e FROM dbo.events e CROSS JOIN dbo.retention_settings r
                WHERE r.id=1 AND r.event_days IS NOT NULL AND e.occurred_at<DATEADD(day,-r.event_days,SYSDATETIMEOFFSET())
                AND e.crop_relative_path IS NULL""",max(1,min(batch,500)))
            return {"crops":len(rows),"events":cur.rowcount}

    def overview_counts(self,actor):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            day=datetime.now(timezone(timedelta(hours=8))).date()
            count=cur.execute("SELECT COUNT(*) FROM dbo.vehicles WHERE active=1 AND (expires_on IS NULL OR expires_on>=?)",day).fetchone()[0]
            row=self._record(cur.execute("""SELECT COUNT(*) AS events_24h,
                COALESCE(SUM(CASE WHEN decision='AUTHORIZED' THEN 1 ELSE 0 END),0) AS authorized_24h,
                COALESCE(SUM(CASE WHEN decision='DENIED' THEN 1 ELSE 0 END),0) AS denied_24h
                FROM dbo.events WHERE occurred_at>=DATEADD(hour,-24,SYSDATETIMEOFFSET())"""))
            return {**row,"registered_vehicles":count}

    def sync_alerts(self,current):
        with self.transaction() as cur:
            lock=cur.execute("DECLARE @r int; EXEC @r=sys.sp_getapplock @Resource='LPR_ALERTS',@LockMode='Exclusive',@LockOwner='Transaction',@LockTimeout=3000; SELECT @r").fetchone()
            if not lock or lock[0]<0:raise RuntimeError("Alert journal unavailable")
            active={r["alert_key"]:r["id"] for r in self._records(cur.execute("SELECT id,alert_key FROM dbo.operational_alerts WHERE cleared_at IS NULL"))}
            for key,severity in current.items():
                if key in active:cur.execute("UPDATE dbo.operational_alerts SET last_at=SYSDATETIMEOFFSET(),severity=? WHERE id=?",severity,active[key])
                else:cur.execute("INSERT dbo.operational_alerts(alert_key,severity,first_at,last_at) VALUES(?,?,SYSDATETIMEOFFSET(),SYSDATETIMEOFFSET())",key,severity)
            for key,ident in active.items():
                if key not in current:cur.execute("UPDATE dbo.operational_alerts SET cleared_at=SYSDATETIMEOFFSET() WHERE id=?",ident)

    def alarms(self,actor):
        with self.transaction() as cur:
            if not cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",actor).fetchone():
                raise PermissionError("LPR permission required")
            return self._records(cur.execute("""SELECT TOP 200 id,alert_key,severity,
            CONVERT(varchar(40),first_at,127) AS first_at,CONVERT(varchar(40),last_at,127) AS last_at,
            CONVERT(varchar(40),cleared_at,127) AS cleared_at,acknowledged_by,
            CONVERT(varchar(40),acknowledged_at,127) AS acknowledged_at FROM dbo.operational_alerts
            ORDER BY CASE WHEN cleared_at IS NULL THEN 0 ELSE 1 END,id DESC"""))

    def acknowledge_alarm(self,actor,ident):
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if cur.execute("""UPDATE dbo.operational_alerts SET acknowledged_by=?,acknowledged_at=SYSDATETIMEOFFSET()
              WHERE id=? AND cleared_at IS NULL AND acknowledged_at IS NULL""",actor,ident).rowcount!=1:
                raise ValueError("Alarm unavailable or already acknowledged")
            self._audit(cur,actor,"ALARM_ACK",ident)
