"""Operational alert episodes: deduplicated, auditable, no plate data."""
from datetime import datetime,timezone
from pathlib import Path
import os
import shutil
from .diagnostics import camera_diagnostics

def stamp():return datetime.now(timezone.utc).isoformat(timespec="seconds")

def collect(configured,info,storage_path,configuration_errors=()):
    health=camera_diagnostics(configured,info)
    result={f"camera:{x['camera_id']}:{x['code']}":x["severity"] for x in health["alerts"]}
    if not health["enabled"]:result["system:NO_ENABLED_CAMERA"]="warning"
    for ident in configuration_errors:result[f"camera:{ident}:CONFIGURATION_OR_RECOVERY_FAILED"]="critical"
    try:
        path=Path(storage_path)
        while not path.exists() and path.parent!=path:path=path.parent
        minimum=int(os.getenv("LPR_MIN_FREE_MB","1024"))
        if minimum<1:raise ValueError()
        if shutil.disk_usage(path).free<minimum*1024*1024:result["system:LOW_STORAGE"]="critical"
    except (OSError,ValueError):result["system:STORAGE_CHECK_FAILED"]="warning"
    return result

def init(conn):
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS operational_alerts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,alert_key TEXT NOT NULL,severity TEXT NOT NULL,
        first_at TEXT NOT NULL,last_at TEXT NOT NULL,cleared_at TEXT,acknowledged_by TEXT,acknowledged_at TEXT);
      CREATE UNIQUE INDEX IF NOT EXISTS one_active_operational_alert ON operational_alerts(alert_key) WHERE cleared_at IS NULL;
    """)

def sync_sqlite(conn,current,at=None):
    at=at or stamp()
    active={r["alert_key"]:r for r in conn.execute("SELECT * FROM operational_alerts WHERE cleared_at IS NULL")}
    for key,severity in current.items():
        if key in active:
            conn.execute("UPDATE operational_alerts SET last_at=?,severity=? WHERE id=?",(at,severity,active[key]["id"]))
        else:
            conn.execute("INSERT INTO operational_alerts(alert_key,severity,first_at,last_at) VALUES(?,?,?,?)",(key,severity,at,at))
    for key,row in active.items():
        if key not in current:conn.execute("UPDATE operational_alerts SET cleared_at=? WHERE id=?",(at,row["id"]))
