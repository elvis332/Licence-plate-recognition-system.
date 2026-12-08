"""Read-only deployment preflight for Valen. No services or firewall changes."""
from pathlib import Path
import argparse
import json
import os
import sqlite3
import re
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parents[1]

def settings(root=ROOT):
    config={**dotenv_values(root/".env"),**os.environ}
    api=int(config.get("LPR_API_PORT","8000"))
    web=int(config.get("LPR_WEB_PORT","5173"))
    if not (1024<=api<=65535 and 1024<=web<=65535 and api!=web):
        raise ValueError("Choose distinct unprivileged API and frontend ports")
    return config,api,web

def check(root=ROOT,server=False,bench_services=False,integration_review=False):
    config,api,web=settings(root)
    issues=[]
    if not (root/"frontend/dist/index.html").is_file(): issues.append("Build frontend/dist on developer PC")
    if not (root/".env").is_file(): issues.append("Create dedicated .env")
    if server:
        issues.append('PRODUCTION BLOCKED: SQL Server persistence, EMS authentication, separate recognition service and screenshot retention are not integrated or accepted')
        if config.get("LPR_LOCAL_NO_AUTH","true").strip().lower() not in ("false","0","no"):
            issues.append("Disable localhost passwordless mode")
        if config.get("LPR_WEB_HOST","127.0.0.1")!="127.0.0.1":
            issues.append("Keep frontend loopback-only behind IT HTTPS proxy")
        if config.get("LPR_SECURE_COOKIES","false").strip().lower()!="true":
            issues.append("Enable secure cookies for IT HTTPS")
        if api==8000 or web==5173 or api==5173 or web==8000:
            issues.append("Choose non-EMS ports (8000/5173 reserved)")
        path=Path(config.get("LPR_DB_PATH","data/lpr.sqlite3"))
        if not path.is_absolute():
            issues.append("Use an absolute, non-synced LPR database location")
        else:
            try:
                with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as con:
                    if not con.execute("SELECT 1 FROM users WHERE role='ADMIN' AND active=1 LIMIT 1").fetchone():
                        issues.append("Create a named active administrator first")
            except sqlite3.Error:
                issues.append("Initialize separate LPR database and named administrator")
    recognition_port=int(config.get("LPR_RECOGNITION_PORT","8002"))
    if bench_services:
        saved=dotenv_values(root/".env")
        if saved.get("LPR_DEPLOYMENT_MODE","bench").lower()!="bench":
            issues.append("Bench service installation requires bench mode")
        if saved.get("LPR_RECOGNITION_MODE")!="service":
            issues.append("Persist LPR_RECOGNITION_MODE=service in .env")
        if saved.get("LPR_LOCAL_NO_AUTH","true").lower() not in ("false","0","no"):
            issues.append("Bench services require named local accounts")
        if saved.get("LPR_WEB_HOST","127.0.0.1")!="127.0.0.1":
            issues.append("Bench services must bind loopback only")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",saved.get("LPR_RECOGNITION_SERVICE_TOKEN") or ""):
            issues.append("Configure a unique persistent recognition token")
        recognition_port=int(saved.get("LPR_RECOGNITION_PORT","8002"))
        api=int(saved.get("LPR_API_PORT","8000"))
        web=int(saved.get("LPR_WEB_PORT","5173"))
        if not all(1024<=p<=65535 for p in (api,web,recognition_port)) or len({api,web,recognition_port})!=3:
            issues.append("Choose three distinct unprivileged ports")
        if {api,web,recognition_port}&{8000,5173}:
            issues.append("Avoid EMS-reserved ports 8000/5173")
        path=Path(saved.get("LPR_DB_PATH","data/lpr.sqlite3"))
        if not path.is_absolute() or "onedrive" in str(path).lower():
            issues.append("Use an absolute non-OneDrive bench database path")
        else:
            try:
                with sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True) as con:
                    if not con.execute("SELECT 1 FROM users WHERE role='ADMIN' AND active=1 LIMIT 1").fetchone():
                        issues.append("Create a named active bench administrator")
            except sqlite3.Error:
                issues.append("Initialize isolated bench database")
        if saved.get("LPR_STORE_CROPS","false").lower() in ("1","true","yes"):
            folder=Path(saved.get("LPR_CROP_DIR",""))
            if not folder.is_absolute() or "onedrive" in str(folder).lower():
                issues.append("Use a private absolute non-OneDrive crop path")
    if integration_review:
        saved=dotenv_values(root/".env")
        if saved.get("LPR_DEPLOYMENT_MODE")!="integration":
            issues.append("Set explicit observation-only integration mode")
        if saved.get("LPR_LOCAL_NO_AUTH","true").lower() not in ("false","0","no"):
            issues.append("Disable local passwordless accounts")
        if saved.get("LPR_WEB_HOST","127.0.0.1")!="127.0.0.1":
            issues.append("Loopback only; approved HTTPS proxy required")
        if saved.get("LPR_RECOGNITION_MODE")!="service":
            issues.append("Independent recognition service required")
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",saved.get("LPR_RECOGNITION_SERVICE_TOKEN") or ""):
            issues.append("Persistent random recognition token required")
        api=int(saved.get("LPR_API_PORT","8000"))
        web=int(saved.get("LPR_WEB_PORT","5173"))
        recognition_port=int(saved.get("LPR_RECOGNITION_PORT","8002"))
        if not all(1024<=p<=65535 for p in (api,web,recognition_port)) or len({api,web,recognition_port})!=3 or {api,web,recognition_port}&{8000,5173}:
            issues.append("Choose distinct non-EMS ports")
        if not saved.get("LPR_SQLSERVER_CONNECTION_STRING"):
            issues.append("SQL connection secret required")
        module=saved.get("LPR_EMS_ADAPTER_MODULE") or ""
        if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*",module):
            issues.append("Approved EMS adapter module required")
        login=saved.get("LPR_EMS_LOGIN_PATH") or ""
        if not login.startswith("/") or login.startswith("//") or login=="/" or chr(92) in login:
            issues.append("Approved EMS login route required")
        crop=Path(saved.get("LPR_CROP_DIR") or "")
        if not crop.is_absolute() or "onedrive" in str(crop).lower():
            issues.append("Absolute private non-OneDrive crop directory required")
        if saved.get("LPR_STORE_CROPS","false").lower() not in ("true","1","yes"):
            issues.append("Enable approved plate crop capture for observation trial")
    return {"ok":not issues,"api_port":api,"web_port":web,"recognition_port":recognition_port,"issues":issues,
            "integration_review_only":integration_review}

def main():
    p=argparse.ArgumentParser()
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--server",action="store_true")
    mode.add_argument("--bench-services",action="store_true")
    mode.add_argument("--integration-review",action="store_true")
    args=p.parse_args()
    try:
        result=check(server=args.server,bench_services=args.bench_services,integration_review=args.integration_review)
    except (ValueError,TypeError):
        result={"ok":False,"issues":["Invalid deployment port configuration"]}
    if args.integration_review and result["ok"]:
        # No migration, account creation or writes. Load the persisted configuration.
        from dotenv import load_dotenv
        load_dotenv(ROOT/".env",override=True)
        try:
            from backend.app.sqlserver import SQLServerRepository
            if not SQLServerRepository().readiness()["ready"]:raise RuntimeError()
        except Exception:
            result["ok"]=False
            result["issues"].append("SQL Server schema/connection verification failed")
    print(json.dumps(result))
    return 0 if result["ok"] else 1

if __name__=="__main__":
    raise SystemExit(main())
