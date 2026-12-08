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

from typing import Literal
from pydantic import BaseModel
from fastapi import HTTPException
from ... import gate_simulation
class TransactionInput(BaseModel):
    lane:Literal["FRONT","B1_CAR","B1_MOTO"]
    evidence:Evidence
class FeedbackInput(BaseModel):
    signal:Literal["OPENED","PASSAGE","FAILED"]

@router.post("/transactions")
def create_transaction(data:TransactionInput,session=Depends(require_admin)):
    return gate_simulation.create(data.lane,data.evidence,session[2])

@router.get("/transactions")
def transactions(session=Depends(require_admin)):
    return gate_simulation.journal()

@router.post("/transactions/{ident}/feedback")
def feedback(ident:str,data:FeedbackInput,session=Depends(require_admin)):
    try:return gate_simulation.feedback(ident,data.signal,session[2])
    except LookupError:raise HTTPException(404,"Simulation not found") from None
