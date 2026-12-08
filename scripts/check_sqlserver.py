"""Read-only SQL Server connectivity/schema check, never prints credentials."""
import json
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parents[1]/'.env')
from backend.app.sqlserver import SQLServerRepository

def main():
    try:
        result=SQLServerRepository().readiness()
        print(json.dumps(result))
        return 0 if result["ready"] else 1
    except Exception:
        print(json.dumps({"ready":False,"error":"SQL Server connection or schema check failed"}))
        return 1

if __name__=="__main__":
    raise SystemExit(main())
