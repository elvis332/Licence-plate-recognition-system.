"""Explicit SQL Server persistence boundary for IT integration; no EMS writes.

This repository is not selected by the bench API. It provides parameterized
production data operations against the reviewed SanderLPR schema. EMS session
validation and the API wiring are separate integration requirements.
"""
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta, date
import math
import os
import json
import uuid
from .recognition import normalize_plate,is_valid_plate
from .lane_policy import WorkSchedule, eligibility


class SQLServerRepository:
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
            return {"schema_version":int(version or 0),"ready":bool(version and version>=2)}

    def role(self, verified_ems_user_id):
        # Callers must first verify the current EMS identity/session.
        with self.transaction() as cur:
            row=cur.execute("SELECT role FROM dbo.lpr_permissions WHERE ems_user_id=?",verified_ems_user_id).fetchone()
            return row[0] if row else None

    VEHICLE_COLUMNS = ("id,plate,owner,owner_kind,vehicle_kind,restricted_access,active,expires_on,"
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
        values=(plate,owner,owner_kind,vehicle_kind,active,restricted,expires)
        with self.transaction() as cur:
            self._require_admin(cur,actor)
            if vehicle_id is None:
                row=cur.execute("INSERT dbo.vehicles(plate,owner,owner_kind,vehicle_kind,active,restricted_access,expires_on) OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?)",*values).fetchone()
                vehicle_id=int(row[0])
                action="VEHICLE_CREATE"
            else:
                changed=cur.execute("UPDATE dbo.vehicles SET plate=?,owner=?,owner_kind=?,vehicle_kind=?,active=?,restricted_access=?,expires_on=?,updated_at=SYSDATETIMEOFFSET() WHERE id=?",*values,vehicle_id).rowcount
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

    def record_observation(self,observation_id,camera_id,plate,confidence,occurred_at,crop_name=None):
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
            prior=self._record(cur.execute("SELECT id,camera_id,plate,decision FROM dbo.events WITH (UPDLOCK,HOLDLOCK) WHERE observation_id=?",obs))
            if prior:
                if prior["camera_id"]!=camera_id or prior["plate"]!=plate:
                    raise ValueError("Observation identifier conflict")
                return prior
            cam=self._record(cur.execute("SELECT access_point_id,direction,enabled FROM dbo.cameras WITH (HOLDLOCK) WHERE id=?",camera_id))
            if not cam or not cam["enabled"]:
                raise ValueError("Camera unavailable")
            lane=cam["access_point_id"]
            schedule=self._record(cur.execute("SELECT settings FROM dbo.lane_schedules WITH (HOLDLOCK) WHERE lane_id=?",lane))
            cfg=WorkSchedule.model_validate_json(schedule["settings"]) if schedule else WorkSchedule()
            vehicle=self._record(cur.execute("SELECT active,expires_on,vehicle_kind,restricted_access FROM dbo.vehicles WITH (HOLDLOCK) WHERE plate=?",plate))
            # SQL schema uses lane restrictions, not the legacy bench zone field.
            decision=eligibility(lane,cfg,when,vehicle)
            days=cur.execute("SELECT crop_days FROM dbo.retention_settings WHERE id=1").fetchone()[0]
            expiry=(when+timedelta(days=days)).isoformat() if crop_name else None
            ident=cur.execute("""INSERT dbo.events(observation_id,camera_id,plate,direction,decision,confidence,occurred_at,crop_relative_path,crop_expires_at,crop_status)
                OUTPUT INSERTED.id VALUES(?,?,?,?,?,?,?,?,?,?)""",
                obs,camera_id,plate,cam["direction"],decision,round(float(confidence),4),when.isoformat(),crop_name,expiry,"SAVED" if crop_name else "MISSING").fetchone()[0]
            return {"id":int(ident),"camera_id":camera_id,"plate":plate,"decision":decision}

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
