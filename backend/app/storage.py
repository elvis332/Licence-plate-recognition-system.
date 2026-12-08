"""SQLite persistence for the standalone Sander LPR pilot."""
from __future__ import annotations

import os
import sqlite3
from . import evidence
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_configured_db = Path(os.getenv("LPR_DB_PATH", "data/lpr.sqlite3"))
DB_PATH = _configured_db if _configured_db.is_absolute() else PROJECT_ROOT / _configured_db


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(DB_PATH), timeout=15)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=15000")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db() -> None:
    with db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS vehicles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate TEXT NOT NULL UNIQUE,
                owner TEXT NOT NULL DEFAULT '',
                zones TEXT NOT NULL CHECK(zones IN ('B1','FRONT','BOTH')),
                active INTEGER NOT NULL DEFAULT 1,
                expires_on TEXT,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS cameras (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                zone TEXT NOT NULL CHECK(zone IN ('B1','FRONT')),
                direction TEXT NOT NULL DEFAULT 'UNSPECIFIED' CHECK(direction IN ('ENTRY','EXIT','UNSPECIFIED')),
                source TEXT NOT NULL,
                roi_left INTEGER NOT NULL DEFAULT 0,
                roi_top INTEGER NOT NULL DEFAULT 0,
                roi_width INTEGER NOT NULL DEFAULT 100,
                roi_height INTEGER NOT NULL DEFAULT 100,
                enabled INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                plate TEXT NOT NULL,
                camera_id INTEGER REFERENCES cameras(id) ON DELETE SET NULL,
                zone TEXT NOT NULL,
                direction TEXT NOT NULL DEFAULT 'UNSPECIFIED' CHECK(direction IN ('ENTRY','EXIT','UNSPECIFIED')),
                decision TEXT NOT NULL,
                confidence REAL NOT NULL,
                source_kind TEXT NOT NULL CHECK(source_kind IN ('CAMERA','TEST')),
                occurred_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('ADMIN','OPERATOR','VIEWER')),
                active INTEGER NOT NULL DEFAULT 1,
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT, actor TEXT NOT NULL,
                action TEXT NOT NULL, target TEXT NOT NULL, status INTEGER NOT NULL,
                occurred_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS gate_policies (
                zone TEXT PRIMARY KEY CHECK(zone IN ('B1','FRONT')),
                settings TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS gate_privileges (
                vehicle_id INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
                zone TEXT NOT NULL CHECK(zone IN ('B1','FRONT')),
                plate_at_grant TEXT NOT NULL,
                main_access INTEGER NOT NULL DEFAULT 0,
                closure_review INTEGER NOT NULL DEFAULT 0,
                expires_on TEXT,
                PRIMARY KEY(vehicle_id,zone)
            );
            CREATE TABLE IF NOT EXISTS lane_schedules (
                lane_id TEXT PRIMARY KEY CHECK(lane_id IN ('B1_CAR','B1_MOTO')),
                settings TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS audit_time ON audit_log(occurred_at DESC);
            CREATE INDEX IF NOT EXISTS events_time ON events(occurred_at DESC);
            CREATE INDEX IF NOT EXISTS events_plate_time ON events(plate, occurred_at DESC);
        """)
        from . import visitors
        visitors.init(conn)
        from . import gate_simulation
        gate_simulation.init(conn)
        from . import operational_alarms
        operational_alarms.init(conn)
        # Additive migration: old registrations and observations are preserved.
        vehicle_columns = {row["name"] for row in conn.execute("PRAGMA table_info(vehicles)")}
        for field, definition in (
            ("owner_kind", "TEXT NOT NULL DEFAULT 'UNSPECIFIED' CHECK(owner_kind IN ('EMPLOYEE','CUSTOMER','UNSPECIFIED'))"),
            ("vehicle_kind", "TEXT NOT NULL DEFAULT 'UNSPECIFIED' CHECK(vehicle_kind IN ('CAR','MOTORCYCLE','UNSPECIFIED'))"),
            ("restricted_access", "INTEGER NOT NULL DEFAULT 0 CHECK(restricted_access IN (0,1))"),
        ):
            if field not in vehicle_columns:
                conn.execute(f"ALTER TABLE vehicles ADD COLUMN {field} {definition}")
        event_columns = {row["name"] for row in conn.execute("PRAGMA table_info(events)")}
        for field, definition in (("crop_name","TEXT"),("crop_status","TEXT NOT NULL DEFAULT 'NOT_CAPTURED'"),("visitor_permit_id","INTEGER")):
            if field not in event_columns:
                conn.execute(f"ALTER TABLE events ADD COLUMN {field} {definition}")
        # ROI defaults keep old cameras at full-frame without losing configurations.
        camera_columns = {row["name"] for row in conn.execute("PRAGMA table_info(cameras)")}
        for field, default in (("roi_left", 0), ("roi_top", 0),
                               ("roi_width", 100), ("roi_height", 100)):
            if field not in camera_columns:
                conn.execute(
                    f"ALTER TABLE cameras ADD COLUMN {field} INTEGER NOT NULL DEFAULT {default}"
                )
        # Preserve previously registered cameras and existing event records.
        for table in ("cameras", "events"):
            fields = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            if "direction" not in fields:
                conn.execute(
                    f"ALTER TABLE {table} ADD COLUMN direction TEXT NOT NULL "
                    "DEFAULT 'UNSPECIFIED' CHECK(direction IN ('ENTRY','EXIT','UNSPECIFIED'))"
                )


def rows(query: str, params: tuple = ()) -> list[dict]:
    with db() as conn:
        return [dict(row) for row in conn.execute(query, params).fetchall()]


def one(query: str, params: tuple = ()) -> dict | None:
    with db() as conn:
        result = conn.execute(query, params).fetchone()
        return dict(result) if result else None


def execute(query: str, params: tuple = ()) -> int:
    with db() as conn:
        cursor = conn.execute(query, params)
        return int(cursor.lastrowid)


def normalize_record(row: dict) -> dict:
    row = dict(row)
    if "active" in row:
        row["active"] = bool(row["active"])
    if "enabled" in row:
        row["enabled"] = bool(row["enabled"])
    if "restricted_access" in row:
        row["restricted_access"] = bool(row["restricted_access"])
    return row


def _decision_from_record(record, zone: str) -> str:
    # Factory timezone is UTC+08:00. Windows Python need not have tzdata installed.
    today = datetime.now(timezone(timedelta(hours=8))).date().isoformat()
    if not record or not record["active"]:
        return "DENIED"
    if record["zones"] not in ("BOTH", zone):
        return "DENIED"
    if record["expires_on"] and record["expires_on"] < today:
        return "DENIED"
    return "AUTHORIZED"


def decision(plate: str, zone: str) -> str:
    """Eligibility only: this NEVER opens a gate."""
    from . import visitors
    with db() as conn:
        record=conn.execute("SELECT * FROM vehicles WHERE plate=?",(plate,)).fetchone()
        return _decision_from_record(record,zone) if record else visitors.eligibility(conn,plate,zone,visitors.now())[0]


def log_event(plate: str, zone: str, confidence: float,
              camera_id: int | None = None, source_kind: str = "CAMERA",
              direction: str = "UNSPECIFIED", *, evidence_jpeg: bytes | None = None) -> dict:
    if direction not in ("ENTRY", "EXIT", "UNSPECIFIED"):
        raise ValueError("Invalid camera direction")
    crop_name = None
    crop_status = "DISABLED"
    if source_kind=="CAMERA" and evidence.enabled():
        crop_status = "MISSING"
        if evidence_jpeg:
            try:
                crop_name = evidence.save(DB_PATH,evidence_jpeg)
                crop_status = "SAVED"
            except (OSError,ValueError):
                crop_status = "WRITE_FAILED"
    try:
        with db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            record = conn.execute("SELECT * FROM vehicles WHERE plate=?", (plate,)).fetchone()
            from . import visitors
            at=visitors.now()
            result,permit_id=(_decision_from_record(record,zone),None) if record else visitors.eligibility(conn,plate,zone,at)
            cursor = conn.execute(
                """INSERT INTO events(plate,camera_id,zone,direction,decision,confidence,source_kind,occurred_at,crop_name,crop_status,visitor_permit_id)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                (plate, camera_id, zone, direction, result, round(float(confidence), 4), source_kind, utcnow(),crop_name,crop_status,permit_id),
            )
            event_id=cursor.lastrowid
            if (source_kind=="CAMERA" and zone=="FRONT" and direction=="ENTRY" and
                    not record and result=="DENIED" and permit_id is None and camera_id is not None and confidence>=.80):
                camera=conn.execute("SELECT zone,direction,enabled FROM cameras WHERE id=?",(camera_id,)).fetchone()
                if camera and camera["enabled"] and camera["zone"]=="FRONT" and camera["direction"]=="ENTRY":
                    visitors.pending_request(conn,plate,"CAMERA",event_id,camera_id,at)
            row = conn.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return public_event(row)
    except Exception:
        if crop_name:
            evidence.remove(DB_PATH,crop_name)
        raise


def crop_cutoff(now=None):
    now=now or datetime.now(timezone.utc)
    return (now-timedelta(days=evidence.retention_days())).isoformat(timespec="seconds")


def public_event(row):
    row=dict(row)
    name=row.pop("crop_name",None)
    row["has_crop"]=bool(name and row["occurred_at"]>=crop_cutoff())
    return row


def purge_crops():
    cutoff=crop_cutoff()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        rows=conn.execute("SELECT id,crop_name FROM events WHERE crop_name IS NOT NULL AND occurred_at<?",(cutoff,)).fetchall()
        for row in rows:
            evidence.remove(DB_PATH,row["crop_name"])
            conn.execute("UPDATE events SET crop_name=NULL,crop_status='EXPIRED' WHERE id=?",(row["id"],))
        return len(rows)


def event_retention_cutoff(now=None):
    """Zero means indefinite retention. Explicit existing configurations remain honored."""
    days = int(os.getenv("LPR_RETENTION_DAYS", "0"))
    if not 0 <= days <= 36500:
        raise ValueError("Invalid event retention days")
    if days == 0:
        return None
    now = now or datetime.now(timezone.utc)
    return (now - timedelta(days=days)).isoformat(timespec="seconds")


def purge_old_events() -> int:
    cutoff = event_retention_cutoff()
    if cutoff is None:
        return 0
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for row in conn.execute("SELECT crop_name FROM events WHERE occurred_at < ? AND crop_name IS NOT NULL",(cutoff,)):
            evidence.remove(DB_PATH,row["crop_name"])
        cursor = conn.execute("DELETE FROM events WHERE occurred_at < ?", (cutoff,))
        return cursor.rowcount

def visitor_permit_token(plate):
    from . import visitors
    with db() as conn:
        if conn.execute("SELECT id FROM vehicles WHERE plate=?",(plate,)).fetchone():
            return None
        row=visitors.active_permit(conn,plate,visitors.now())
        return row["id"] if row else None
