"""SQL review-only independent recognition launch; requires IT configuration."""
from pathlib import Path
import os
from dotenv import load_dotenv

def main():
    load_dotenv(Path(__file__).resolve().parents[1]/".env")
    if os.getenv("LPR_DEPLOYMENT_MODE")!="integration":
        raise SystemExit("Explicit integration mode required; no production authorization")
    import uvicorn
    from backend.app.sql_runtime import SQLRecognitionRuntime
    from backend.app.sqlserver import SQLServerRepository
    from backend.app.recognition_service import make_app
    from backend.app.recognition_link import settings
    repo=SQLServerRepository()
    if not repo.readiness()["ready"]:raise SystemExit("Approved SQL schema required")
    # Ref names are mapped to separately provisioned environment secrets.
    def resolve(ref):
        return os.getenv("LPR_CAMERA_SECRET_"+ref)
    runtime=SQLRecognitionRuntime(repo,resolve,os.environ["LPR_CROP_DIR"])
    port,_=settings()
    uvicorn.run(make_app(sql_runtime=runtime),host="127.0.0.1",port=port,workers=1,access_log=False,proxy_headers=False)

if __name__=="__main__":main()
