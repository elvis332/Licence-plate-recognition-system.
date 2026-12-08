from fastapi import APIRouter,Depends
from ... import storage,accounts
from ...safety import Evidence,assess
from ..security import require_admin
router=APIRouter(prefix="/api/safety")

@router.post("/simulate")
def simulate(data:Evidence,session=Depends(require_admin)):
    result=assess(data)
    accounts.audit(session[2],"SAFETY_SIMULATION","PERMITTED" if result["simulated_request_permitted"] else "BLOCKED",200)
    return result
