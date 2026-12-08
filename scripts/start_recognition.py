"""Launch independently supervised recognition process, loopback only."""
from pathlib import Path
from dotenv import load_dotenv

def main():
    root=Path(__file__).resolve().parents[1]
    load_dotenv(root/".env")
    from backend.app.recognition_link import settings
    import uvicorn
    port,_=settings()
    uvicorn.run("backend.app.recognition_service:app",host="127.0.0.1",
                port=port,workers=1,access_log=False,proxy_headers=False)

if __name__=="__main__":
    main()
