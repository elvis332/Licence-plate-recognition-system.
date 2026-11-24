"""accounts API routes."""
from __future__ import annotations

from typing import Literal

import sqlite3

import numpy as np
from fastapi import Depends, HTTPException, Query

from pydantic import BaseModel, Field
from ... import storage, accounts

from ..security import require_admin

from fastapi import APIRouter

router = APIRouter()

class NewUser(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=12, max_length=256)
    role: Literal["ADMIN","OPERATOR","VIEWER"]

class EditUser(BaseModel):
    role: Literal["ADMIN","OPERATOR","VIEWER"]
    active: bool
    password: str | None = Field(default=None, min_length=12, max_length=256)

@router.get("/api/users")
def users(session=Depends(require_admin)):
    return accounts.list_users()

@router.post("/api/users",status_code=201)
def add_user(data: NewUser, session=Depends(require_admin)):
    if data.username.lower() in ("bootstrap","local_pilot"):
        raise HTTPException(422,"Reserved account name")
    try:
        return accounts.create_user(data.username.lower(),data.password,data.role,session[2])
    except sqlite3.IntegrityError:
        raise HTTPException(409,"Username already exists") from None
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from None

@router.put("/api/users/{ident}")
def change_user(ident:int,data:EditUser,session=Depends(require_admin)):
    try:
        return accounts.update_user(ident,data.role,data.active,data.password,session[2])
    except LookupError:
        raise HTTPException(404,"User not found") from None
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from None

@router.get("/api/audit")
def audit_list(limit:int=Query(100,ge=1,le=500),session=Depends(require_admin)):
    return storage.rows("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",(limit,))

