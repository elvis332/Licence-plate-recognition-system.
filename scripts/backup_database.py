"""Create an integrity-checked standalone LPR SQLite backup."""
from __future__ import annotations
import argparse
import os
import sqlite3
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
from backend.app import storage

def backup(source: Path, destination: Path) -> Path:
    source, destination = source.resolve(), destination.resolve()
    if not source.is_file():
        raise FileNotFoundError("Source LPR database does not exist")
    if source == destination or destination.exists():
        raise FileExistsError("Refusing to overwrite an existing database")
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        src = sqlite3.connect(source.as_uri()+"?mode=ro", uri=True, timeout=15)
        try:
            dst = sqlite3.connect(str(destination))
            try:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("Backup integrity check failed")
            finally:
                dst.close()
        finally:
            src.close()
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print("Backup verified:", backup(storage.DB_PATH, args.output))
    print("Use an IT-approved restricted folder; backups contain plate data and camera credentials.")

if __name__ == "__main__":
    main()
