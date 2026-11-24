"""auth API routes."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets

import time

import numpy as np
from fastapi import Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from ... import storage, accounts

from ..security import SESSION_COOKIE, SESSION_SECONDS, sessions, login_attempts, local_passwordless_mode, is_loopback_request, require_auth

from fastapi import APIRouter

router = APIRouter()

class LoginIn(BaseModel):
    username: str = Field(default="admin", max_length=64)
    password: str = Field(max_length=256)

@router.post("/api/login")
def login(data: LoginIn, request: Request):
    if local_passwordless_mode():
        if not is_loopback_request(request):
            raise HTTPException(403, "Passwordless pilot is restricted to localhost")
        return {"authenticated": True, "csrf": "local", "local_no_auth": True,
                "username":"LOCAL_PILOT","role":"ADMIN"}
    remote = request.client.host if request.client else "unknown"
    now = time.time()
    history = [stamp for stamp in login_attempts.get(remote, []) if now - stamp < 600]
    if len(history) >= 8:
        raise HTTPException(429, "Too many attempts; try again later")
    username = data.username.strip().lower()
    account = storage.one("SELECT * FROM users WHERE username=?", (username,))
    named = storage.one("SELECT id FROM users LIMIT 1")
    if named:
        valid = bool(account and account["active"] and accounts.verify(data.password, account["password_hash"]))
        actor, role, version = (account["username"], account["role"], account["version"]) if account else ("UNKNOWN","VIEWER",0)
    else:
        expected = os.getenv("LPR_ADMIN_PASSWORD", "")
        valid = username == "admin" and len(expected) >= 12 and hmac.compare_digest(
            hashlib.sha256(data.password.encode()).digest(), hashlib.sha256(expected.encode()).digest())
        actor, role, version = "BOOTSTRAP", "ADMIN", 0
    if not valid:
        login_attempts[remote] = (history + [now])[-8:]
        accounts.audit("UNKNOWN", "LOGIN_FAILED", "login", 401)
        raise HTTPException(401, "Invalid credentials")
    login_attempts.pop(remote, None)
    token, csrf = secrets.token_urlsafe(40), secrets.token_urlsafe(32)
    accounts.audit(actor,"LOGIN","login",200)
    sessions[token] = (now + SESSION_SECONDS, csrf, actor, role, version)
    response = JSONResponse({"authenticated": True, "csrf": csrf, "username":actor,"role":role})
    response.set_cookie(
        SESSION_COOKIE, token, httponly=True, samesite="strict",
        secure=os.getenv("LPR_SECURE_COOKIES", "false").lower() == "true",
        max_age=SESSION_SECONDS, path="/",
    )
    return response

@router.get("/api/me")
def me(session=Depends(require_auth)):
    return {"authenticated": True, "csrf": session[1], "mode": "OBSERVE_ONLY",
            "local_no_auth": local_passwordless_mode(), "username":session[2],"role":session[3]}

@router.post("/api/logout")
def logout(request: Request, session=Depends(require_auth)):
    if local_passwordless_mode():
        return {"ok": True}
    accounts.audit(session[2],"LOGOUT","logout",200)
    sessions.pop(request.cookies.get(SESSION_COOKIE, ""), None)
    response = JSONResponse({"ok": True})
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response

