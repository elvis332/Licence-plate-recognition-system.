"""Authentication, session state and role dependencies."""
from __future__ import annotations
import hmac
import os
import time
from fastapi import Depends, HTTPException, Request
from .. import storage

SESSION_COOKIE = "sander_lpr_session"
SESSION_SECONDS = 12 * 60 * 60
sessions: dict[str, tuple[float, str, str, str, int]] = {}
login_attempts: dict[str, list[float]] = {}
def local_passwordless_mode() -> bool:
    """Pilot convenience ONLY; passwordless API access is permitted from loopback."""
    return os.getenv("LPR_LOCAL_NO_AUTH", "true").strip().lower() in ("1", "yes", "true")


def is_loopback_request(request: Request) -> bool:
    import ipaddress
    try:
        return bool(request.client and ipaddress.ip_address(request.client.host).is_loopback)
    except ValueError:
        return False


def require_auth(request: Request) -> tuple[float, str, str, str, int]:
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("sec-fetch-site", "").lower() == "cross-site":
                raise HTTPException(403, "Cross-site changes are not allowed")
            origin = request.headers.get("origin")
            if origin:
                from urllib.parse import urlsplit as parse_origin
                try:
                    parsed = parse_origin(origin)
                    trusted_port = parsed.port in (
                        int(os.getenv("LPR_API_PORT", "8000")),
                        int(os.getenv("LPR_WEB_PORT", "5173")),
                    )
                    trusted_origin = (parsed.scheme == "http" and
                                      parsed.hostname in ("127.0.0.1", "localhost") and trusted_port)
                except ValueError:
                    trusted_origin = False
                if not trusted_origin:
                    raise HTTPException(403, "Untrusted local pilot origin")
        request.state.actor = "LOCAL_PILOT"
        return (float("inf"), "local", "LOCAL_PILOT", "ADMIN", 0)
    token = request.cookies.get(SESSION_COOKIE, "")
    session = sessions.get(token) if token else None
    if not session or session[0] <= time.time():
        if token:
            sessions.pop(token, None)
        raise HTTPException(401, "Login required")
    if session[2] == "BOOTSTRAP":
        if storage.one("SELECT id FROM users LIMIT 1"):
            sessions.pop(token, None)
            raise HTTPException(401, "Named accounts now required; sign in again")
    else:
        account = storage.one("SELECT active,role,version FROM users WHERE username=?", (session[2],))
        if not account or not account["active"] or account["version"] != session[4]:
            sessions.pop(token, None)
            raise HTTPException(401, "Session revoked; sign in again")
    request.state.actor = session[2]
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        supplied = request.headers.get("x-csrf-token", "")
        if not supplied or not hmac.compare_digest(supplied, session[1]):
            raise HTTPException(403, "Invalid CSRF token")
    return session


def require_admin(session=Depends(require_auth)):
    if session[3] != "ADMIN":
        raise HTTPException(403, "Administrator permission required")
    return session


def require_operator(session=Depends(require_auth)):
    if session[3] not in ("ADMIN", "OPERATOR"):
        raise HTTPException(403, "Operator permission required")
    return session


