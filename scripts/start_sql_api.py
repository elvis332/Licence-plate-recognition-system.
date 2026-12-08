"""Launch SQL-only LPR management for an approved observation integration.
The EMS adapter is supplied locally by IT, not implemented with fake accounts.
"""
import importlib
import os
import re
from pathlib import Path
from dotenv import load_dotenv

def create_app():
    root=Path(__file__).resolve().parents[1]
    load_dotenv(root/".env")
    if os.getenv("LPR_DEPLOYMENT_MODE")!="integration" or os.getenv("LPR_LOCAL_NO_AUTH","true").lower() not in ("false","0","no"):
        raise RuntimeError("Explicit SQL integration mode and EMS authentication required")
    module=os.getenv("LPR_EMS_ADAPTER_MODULE","")
    if not re.fullmatch(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*",module):
        raise RuntimeError("Approved EMS adapter module required")
    provider=importlib.import_module(module).create_provider()
    if not callable(getattr(provider,"verify",None)) or not callable(getattr(provider,"user_exists",None)):
        raise RuntimeError("EMS identity contract not implemented")
    from backend.app.sqlserver import SQLServerRepository
    from backend.app.sql_host import create_management_app
    from backend.app.recognition_link import RemoteCameras,settings
    from backend.app import evidence
    repo=SQLServerRepository()
    if not repo.readiness()["ready"]:raise RuntimeError("Approved SQL schema required")
    settings()
    crop=Path(os.environ["LPR_CROP_DIR"])
    if not crop.is_absolute() or evidence.root(crop.parent/"unused.sqlite3")!=crop:
        raise RuntimeError("Private absolute crop directory required")
    def read_crop(name):
        with evidence.path_for(crop.parent/"unused.sqlite3",name).open("rb") as file:
            return file.read(evidence.MAX_BYTES+1)
    login=os.environ["LPR_EMS_LOGIN_PATH"]
    if login=="/":raise RuntimeError("Approved EMS login route required")
    return create_management_app(repo,provider,RemoteCameras(),read_crop,login,os.getenv("LPR_EMS_ACCOUNTS_PATH"),root/"frontend/dist")

def main():
    import uvicorn
    app=create_app()
    uvicorn.run(app,host="127.0.0.1",port=int(os.environ.get("LPR_API_PORT","8001")),
                workers=1,access_log=False,proxy_headers=False)
if __name__=="__main__":main()
