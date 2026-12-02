"""Verify an LPR backup by restoring it into a temporary isolated database.

Never opens the live database for writing; never replaces a service database.
"""
from __future__ import annotations
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile

REQUIRED=("vehicles","cameras","events","users","audit_log","gate_policies","gate_privileges")

def verify_backup(source:Path):
    source=source.resolve()
    if not source.is_file():
        raise ValueError("Backup does not exist")
    with tempfile.TemporaryDirectory(prefix="lpr-recovery-") as temp:
        target=Path(temp)/"restore.sqlite3"
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src:
            with closing(sqlite3.connect(target)) as restored:
                src.backup(restored)
                checks=restored.execute("PRAGMA integrity_check").fetchall()
                if checks!=[("ok",)]:
                    raise ValueError("Integrity check failed")
                tables={r[0] for r in restored.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if not set(REQUIRED)<=tables:
                    raise ValueError("Backup is missing required LPR tables")
                if restored.execute("PRAGMA foreign_key_check").fetchone():
                    raise ValueError("Backup has inconsistent foreign keys")
                counts={name:restored.execute("SELECT COUNT(*) FROM "+name).fetchone()[0] for name in REQUIRED}
    return {"ok":True,"counts":counts,"live_database_modified":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup",type=Path)
    args=parser.parse_args()
    print(json.dumps(verify_backup(args.backup)))

if __name__=="__main__":
    main()
