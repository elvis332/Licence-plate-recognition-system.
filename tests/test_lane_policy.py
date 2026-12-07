from datetime import datetime, timezone
from backend.app.lane_policy import WorkSchedule, mode, eligibility

def test_lane_schedule_boundary_and_exact_vehicle_permit():
    at=datetime.fromisoformat("2026-12-07T08:00:00+08:00")
    late=datetime.fromisoformat("2026-12-07T19:00:00+08:00")
    s=WorkSchedule(enabled=True)
    v={"active":1,"zones":"BOTH","vehicle_kind":"CAR","restricted_access":False,"expires_on":None}
    assert mode("FRONT",s,at)=="CONTROLLED"
    assert mode("B1_CAR",WorkSchedule(),at)=="NOT_CONFIGURED"
    assert mode("B1_CAR",s,at)=="WORK_HOURS_OPEN"
    assert mode("B1_CAR",s,late)=="RESTRICTED"
    assert eligibility("B1_CAR",s,at,v)=="AUTHORIZED"
    assert eligibility("B1_CAR",s,late,v)=="DENIED"
    assert eligibility("B1_CAR",s,late,{**v,"restricted_access":True})=="AUTHORIZED"
    assert eligibility("B1_MOTO",s,at,v)=="DENIED"
    assert eligibility("FRONT",s,at,None)=="DENIED"
    assert eligibility("B1_CAR",WorkSchedule(),at,v)=="UNVERIFIED"
