"""Administrator-managed simulation settings and hypothetical evaluation only."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from ... import storage, accounts
from ...gate_policy import Policy, Scenario, Zone, TAIPEI, evaluate
from ..security import require_admin

router=APIRouter(prefix="/api/gate-policy")

class Grant(BaseModel):
    main_access: bool=False
    closure_review: bool=False
    expires_on: date | None=None

class Simulation(BaseModel):
    vehicle_id: int
    zone: Zone
    scenario: Scenario

def settings(zone):
    row=storage.one("SELECT settings FROM gate_policies WHERE zone=?",(zone,))
    return Policy.model_validate_json(row["settings"]) if row else Policy()

@router.get("")
def get_policy(session=Depends(require_admin)):
    return {"simulation_only":True,"control_enabled":False,
            "policies":{z:settings(z).model_dump() for z in ("B1","FRONT")},
            "grants":storage.rows("SELECT g.vehicle_id,g.zone,g.main_access,g.closure_review,g.expires_on FROM gate_privileges g JOIN vehicles v ON v.id=g.vehicle_id AND v.plate=g.plate_at_grant")}

@router.put("/{zone}")
def update_policy(zone:Zone,data:Policy,session=Depends(require_admin)):
    with storage.db() as conn:
        conn.execute("INSERT INTO gate_policies(zone,settings) VALUES(?,?) ON CONFLICT(zone) DO UPDATE SET settings=excluded.settings",(zone,data.model_dump_json()))
        accounts.audit(session[2],"GATE_POLICY_UPDATE",zone,200,conn)
    return {"simulation_only":True,"policy":data.model_dump()}

@router.put("/grants/{vehicle_id}/{zone}")
def grant(vehicle_id:int,zone:Zone,data:Grant,session=Depends(require_admin)):
    if data.closure_review and not data.main_access:
        raise HTTPException(422,"Closure review requires main-gate privilege")
    if data.main_access and data.expires_on is None:
        raise HTTPException(422,"A main-gate grant requires an expiry date")
    with storage.db() as conn:
        vehicle=conn.execute("SELECT plate,zones,active FROM vehicles WHERE id=?",(vehicle_id,)).fetchone()
        if not vehicle:
            raise HTTPException(404,"Vehicle not found")
        if data.main_access and (not vehicle["active"] or vehicle["zones"] not in (zone,"BOTH")):
            raise HTTPException(422,"Vehicle is not registered for this entrance")
        conn.execute("""INSERT INTO gate_privileges(vehicle_id,zone,plate_at_grant,main_access,closure_review,expires_on)
            VALUES(?,?,?,?,?,?) ON CONFLICT(vehicle_id,zone) DO UPDATE SET plate_at_grant=excluded.plate_at_grant,
            main_access=excluded.main_access,closure_review=excluded.closure_review,expires_on=excluded.expires_on""",
            (vehicle_id,zone,vehicle["plate"],int(data.main_access),int(data.closure_review),data.expires_on.isoformat() if data.expires_on else None))
        accounts.audit(session[2],"GATE_PRIVILEGE_UPDATE",f"{vehicle_id}:{zone}",200,conn)
    return {"simulation_only":True,"saved":True}

@router.post("/simulate")
def simulate(data:Simulation,session=Depends(require_admin)):
    local_date=data.scenario.at.astimezone(TAIPEI).date().isoformat()
    v=storage.one("SELECT * FROM vehicles WHERE id=?",(data.vehicle_id,))
    if not v:
        raise HTTPException(404,"Vehicle not found")
    eligible=bool(v["active"] and v["zones"] in (data.zone,"BOTH") and (not v["expires_on"] or v["expires_on"]>=local_date))
    g=storage.one("SELECT * FROM gate_privileges WHERE vehicle_id=? AND zone=? AND plate_at_grant=?",(data.vehicle_id,data.zone,v["plate"]))
    main=bool(g and g["main_access"] and g["expires_on"] and g["expires_on"]>=local_date)
    closure=bool(main and g["closure_review"])
    # Hypothetical input only; never consume live sensor/recognizer events.
    return evaluate(settings(data.zone),data.scenario,eligible,main,closure)
