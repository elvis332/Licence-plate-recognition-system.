"""Service entry point. Single process; never exposes API to LAN directly."""
from pathlib import Path
import os
import logging
from dotenv import load_dotenv
import uvicorn

def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s %(message)s')
    root=Path(__file__).resolve().parents[1]
    load_dotenv(root/".env")
    uvicorn.run("backend.app.api.main:app",host="127.0.0.1",
                port=int(os.getenv("LPR_API_PORT","8000")),workers=1,
                access_log=False,proxy_headers=False)

if __name__=="__main__":
    main()
