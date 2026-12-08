"""SQL-only management application factory for approved EMS adapter integration."""
from pathlib import Path
from fastapi import FastAPI,HTTPException
from fastapi.responses import FileResponse,JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from .sql_api import build_router
from .http_boundary import SECURITY_HEADERS

def local_path(value):
    if not isinstance(value,str) or not value.startswith("/") or value.startswith("//") or chr(92) in value or any(ord(c)<32 for c in value):
        raise ValueError("Use approved same-origin EMS path")
    return value

def create_management_app(repo,identity_provider,recognition_client=None,evidence_reader=None,
                          ems_login_path="/",ems_accounts_path=None,dist=None):
    # No SQLite initialization, local password routes or gate output routes.
    login=local_path(ems_login_path)
    accounts=local_path(ems_accounts_path) if ems_accounts_path else None
    app=FastAPI(title="Sander LPR SQL integration",version="4.0.0",docs_url=None,redoc_url=None,openapi_url=None)
    @app.middleware("http")
    async def headers(request,call_next):
        response=await call_next(request)
        for key,value in SECURITY_HEADERS.items():response.headers[key]=value
        if request.url.path.startswith("/api/"):response.headers["Cache-Control"]="no-store"
        return response
    @app.exception_handler(RequestValidationError)
    async def invalid(request,exc):
        return JSONResponse({"detail":"Invalid request"},status_code=422)
    @app.get("/api/public-config")
    def config():
        return {"identity":"EMS","backend":"SQL_SERVER","login_path":login,"accounts_path":accounts}
    @app.get("/api/health")
    def health():
        try:ready=repo.readiness()["ready"]
        except Exception:ready=False
        return JSONResponse({"service":"sander-lpr","status":"ok" if ready else "degraded","mode":"OBSERVE_ONLY"},status_code=200 if ready else 503)
    app.include_router(build_router(repo,identity_provider,evidence_reader,recognition_client))
    if dist:
        dist=Path(dist)
        app.mount("/assets",StaticFiles(directory=dist/"assets"),name="assets")
        @app.get("/")
        def index():return FileResponse(dist/"index.html")
        @app.get("/sander-logo.png")
        def logo():
            p=dist/"sander-logo.png"
            if not p.is_file():raise HTTPException(404,"Brand asset unavailable")
            return FileResponse(p)
    return app
