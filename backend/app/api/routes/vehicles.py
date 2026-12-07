"""vehicles API routes."""
from __future__ import annotations
from datetime import date
from typing import Literal

import sqlite3

from fastapi import Depends, HTTPException

from pydantic import BaseModel, Field, field_validator
from ... import storage, accounts
from ...recognition import is_valid_plate, normalize_plate

from ..security import require_auth, require_operator

from fastapi import APIRouter

router = APIRouter()

class VehicleInput(BaseModel):
    plate: str = Field(min_length=5, max_length=16)
    owner: str = Field(default="", max_length=120)
    zones: Literal["B1", "FRONT", "BOTH"] = "BOTH"
    owner_kind: Literal["EMPLOYEE", "CUSTOMER", "UNSPECIFIED"] = "UNSPECIFIED"
    vehicle_kind: Literal["CAR", "MOTORCYCLE", "UNSPECIFIED"] = "UNSPECIFIED"
    restricted_access: bool = False
    active: bool = True
    expires_on: date | None = None

    @field_validator("plate")
    @classmethod
    def plate_format(cls, value: str):
        plate = normalize_plate(value)
        if not is_valid_plate(plate):
            raise ValueError("Enter a supported Taiwan plate, e.g. ABC-1234 or 1234-AB")
        return plate

@router.get("/api/vehicles")
def list_vehicles(session=Depends(require_auth)):
    return [storage.normalize_record(row) for row in
            storage.rows("SELECT * FROM vehicles ORDER BY plate")]

@router.post("/api/vehicles", status_code=201)
def create_vehicle(data: VehicleInput, session=Depends(require_operator)):
    try:
        with storage.db() as conn:
            ident = conn.execute(
                "INSERT INTO vehicles (plate,owner,zones,active,expires_on,created_at,owner_kind,vehicle_kind,restricted_access) VALUES (?,?,?,?,?,?,?,?,?)",
                (data.plate, data.owner.strip(), data.zones, int(data.active),
                 data.expires_on.isoformat() if data.expires_on else None, storage.utcnow(),
                 data.owner_kind,data.vehicle_kind,int(data.restricted_access)),
            ).lastrowid
            accounts.audit(session[2],"VEHICLE_CREATE",str(ident),201,conn)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Plate is already registered") from None
    return storage.normalize_record(storage.one("SELECT * FROM vehicles WHERE id=?", (ident,)))

@router.put("/api/vehicles/{vehicle_id}")
def update_vehicle(vehicle_id: int, data: VehicleInput, session=Depends(require_operator)):
    if not storage.one("SELECT id FROM vehicles WHERE id=?", (vehicle_id,)):
        raise HTTPException(404, "Vehicle not found")
    try:
        with storage.db() as conn:
            conn.execute("BEGIN IMMEDIATE")
            old = conn.execute("SELECT * FROM vehicles WHERE id=?", (vehicle_id,)).fetchone()
            if not old:
                raise HTTPException(404, "Vehicle not found")
            conn.execute(
                "UPDATE vehicles SET plate=?,owner=?,zones=?,active=?,expires_on=?,owner_kind=?,vehicle_kind=?,restricted_access=? WHERE id=?",
                (data.plate, data.owner.strip(), data.zones, int(data.active),
                 data.expires_on.isoformat() if data.expires_on else None,data.owner_kind,data.vehicle_kind,
                 int(data.restricted_access),vehicle_id),
            )
            accounts.audit(session[2],"VEHICLE_UPDATE",str(vehicle_id),200,conn)
            # A reassigned plate or deactivated vehicle must not inherit old main-gate grants.
            if old["plate"] != data.plate or old["owner"] != data.owner.strip() or old["expires_on"] != (data.expires_on.isoformat() if data.expires_on else None) or not data.active:
                conn.execute("DELETE FROM gate_privileges WHERE vehicle_id=?", (vehicle_id,))
            elif data.zones != "BOTH":
                conn.execute("DELETE FROM gate_privileges WHERE vehicle_id=? AND zone<>?", (vehicle_id,data.zones))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Plate is already registered") from None
    return storage.normalize_record(storage.one("SELECT * FROM vehicles WHERE id=?", (vehicle_id,)))

@router.delete("/api/vehicles/{vehicle_id}")
def delete_vehicle(vehicle_id: int, session=Depends(require_operator)):
    with storage.db() as conn:
        if not conn.execute("UPDATE vehicles SET active=0,restricted_access=0 WHERE id=?", (vehicle_id,)).rowcount:
            raise HTTPException(404, "Vehicle not found")
        conn.execute("DELETE FROM gate_privileges WHERE vehicle_id=?", (vehicle_id,))
        accounts.audit(session[2],"VEHICLE_DEACTIVATE",str(vehicle_id),200,conn)
    return {"deactivated": True}

