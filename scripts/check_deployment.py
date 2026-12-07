"""Read-only deployment preflight for Valen. No services or firewall changes."""
from pathlib import Path
import argparse
import json
import os
import sqlite3
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parents[1]

def settings(root=ROOT):
    config={**dotenv_values(root/".env"),**os.environ}
    api=int(config.get("LPR_API_PORT","8000"))
    web=int(config.get("LPR_WEB_PORT","5173"))
    if not (1024<=api<=65535 and 1024<=web<=65535 and api!=web):
        raise ValueError("Choose distinct unprivileged API and frontend ports")
    return config,api,web

def check(root=ROOT,server=False):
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
    return {"ok":not issues,"api_port":api,"web_port":web,"issues":issues}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--server",action="store_true")
    args=p.parse_args()
    try:
        result=check(server=args.server)
    except (ValueError,TypeError):
        result={"ok":False,"issues":["Invalid deployment port configuration"]}
    print(json.dumps(result))
    return 0 if result["ok"] else 1

if __name__=="__main__":
    raise SystemExit(main())
