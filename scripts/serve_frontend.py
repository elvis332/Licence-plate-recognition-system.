"""Server-side built React frontend + same-origin API proxy (EMS-style).

Local pilot binds 127.0.0.1:5173. In no-password mode, LAN binding is blocked.
Production LAN/TLS and Windows-service configuration require IT approval.
"""
from __future__ import annotations

import http.client
import logging
import os
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dotenv import load_dotenv
from backend.app.http_boundary import passwordless, trusted_local_host, SECURITY_HEADERS

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DIST = ROOT / "frontend" / "dist"
BACKEND_HOST = "127.0.0.1"
BACKEND_PORT = int(os.getenv("LPR_API_PORT", "8000"))
WEB_PORT = int(os.getenv("LPR_WEB_PORT", "5173"))
WEB_HOST = os.getenv("LPR_WEB_HOST", "127.0.0.1")
MAX_API_REQUEST = 10 * 1024 * 1024
HOP_HEADERS = {
    "host", "connection", "keep-alive", "proxy-authenticate",
    "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade",
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DIST), **kwargs)

    def log_message(self, format, *args):
        # Do not include access URLs or plate search queries in service logs.
        return

    def parse_request(self):
        if not super().parse_request():
            return False
        if passwordless() and not trusted_local_host(self.headers.get("Host"), (WEB_PORT,)):
            self.send_error(403, "Untrusted localhost Host")
            return False
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) > 1:
            self.send_error(400, "Unsupported request framing")
            return False
        return True

    def end_headers(self):
        if not self.path.startswith("/api/"):
            for key,value in SECURITY_HEADERS.items():
                self.send_header(key,value)
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self.proxy_api()
        return super().do_GET()

    def do_HEAD(self):
        if self.path.startswith("/api/"):
            return self.proxy_api()
        return super().do_HEAD()

    def do_POST(self):
        return self.proxy_api() if self.path.startswith("/api/") else self.send_error(405)

    def do_PUT(self):
        return self.proxy_api() if self.path.startswith("/api/") else self.send_error(405)

    def do_DELETE(self):
        return self.proxy_api() if self.path.startswith("/api/") else self.send_error(405)

    def proxy_api(self):
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path.startswith("/api/") is False:
            return self.send_error(404)
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_error(400)
        if length < 0 or length > MAX_API_REQUEST:
            return self.send_error(413)
        body = self.rfile.read(length) if length else None
        blocked = HOP_HEADERS | {"forwarded", "x-real-ip"}
        blocked |= {v.strip().lower() for v in self.headers.get("Connection","").split(",")}
        headers = {k:v for k,v in self.headers.items()
                   if k.lower() not in blocked and not k.lower().startswith("x-forwarded-")}
        headers["Host"] = f"{BACKEND_HOST}:{BACKEND_PORT}"
        conn = http.client.HTTPConnection(BACKEND_HOST, BACKEND_PORT, timeout=25)
        try:
            conn.request(self.command, self.path, body=body, headers=headers)
            response = conn.getresponse()
            payload = response.read()
        except (OSError, http.client.HTTPException):
            logging.getLogger("sander-lpr.frontend").warning("BACKEND_PROXY_UNAVAILABLE")
            try:
                self.send_error(502, "Backend API unavailable")
            except OSError:
                pass  # Client left before receiving the error.
            return
        finally:
            conn.close()
        try:
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in HOP_HEADERS and key.lower() != "content-length":
                    self.send_header(key, value)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(payload)
        except OSError:
            # Windows 10053/10054, broken pipe or browser cancellation: downstream
            # write failed. Never attempt a second HTTP response.
            return


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    if not (DIST / "index.html").is_file():
        raise SystemExit("Frontend missing: cd frontend && npm install && npm run build")
    if WEB_HOST != "127.0.0.1":
        raise SystemExit("Frontend must bind to 127.0.0.1; IT supplies the HTTPS reverse proxy")
    with ThreadingHTTPServer((WEB_HOST, WEB_PORT), Handler) as server:
        print(f"Sander LPR UI: http://{WEB_HOST}:{WEB_PORT}")
        server.serve_forever()


if __name__ == "__main__":
    main()
