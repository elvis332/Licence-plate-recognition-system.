from datetime import datetime
import pytest
from fastapi.testclient import TestClient
from backend.app import storage
from backend.app.api.main import app
from backend.app.gate_policy import Policy, Scenario, evaluate

def scenario(**kw):
    values=dict(at="2026-11-24T10:00:00+08:00",direction="ENTRY",position="OUTSIDE",
        main_state="OPEN",barrier_state="CLOSED",position_verified=True,safety_ready=True,
        additional_credential_verified=True)
    values.update(kw)
    return Scenario(**values)

@pytest.mark.parametrize("layout,direction,position,expected",[
    ("MAIN_OUTSIDE","ENTRY","OUTSIDE",["MAIN","BARRIER"]),
    ("MAIN_OUTSIDE","EXIT","INSIDE",["BARRIER","MAIN"]),
    ("MAIN_INSIDE","ENTRY","OUTSIDE",["BARRIER","MAIN"]),
    ("MAIN_INSIDE","EXIT","INSIDE",["MAIN","BARRIER"]),
])
def test_sequence(layout,direction,position,expected):
    result=evaluate(Policy(layout=layout),scenario(at="2026-11-24T22:00:00+08:00",
        direction=direction,position=position,main_state="CLOSED"),True,True,False)
    assert result["conceptual_order"]==expected
    assert result["gate_command_sent"] is False and result["control_enabled"] is False

def test_day_open_and_restricted_permissions():
    p=Policy(layout="MAIN_OUTSIDE")
    assert evaluate(p,scenario(),True,False,False)["conceptual_order"]==["BARRIER"]
    for s in [scenario(main_state="CLOSED"),scenario(at="2026-11-24T22:00:00+08:00")]:
        assert evaluate(p,s,True,False,False)["reason"]=="MAIN_PRIVILEGE_REQUIRED"
    assert evaluate(p,scenario(main_state="CLOSED",additional_credential_verified=False),True,True,False)["decision"]=="HOLD"
    assert evaluate(p,scenario(),False,True,True)["decision"]=="DENIED"

def test_no_layout_uncertainty_and_closure():
    p=Policy(layout="MAIN_OUTSIDE")
    assert evaluate(Policy(),scenario(),True,True,True)["decision"]=="HOLD"
    for s in [scenario(position="BETWEEN"),scenario(position_verified=False),scenario(safety_ready=False),
              scenario(conflicting_request=True),scenario(main_state="UNKNOWN"),scenario(barrier_state="MOVING")]:
        assert not evaluate(p,s,True,True,True)["conceptual_order"]
    r=evaluate(p,scenario(intent="CLOSURE_REVIEW"),True,True,True)
    assert r["decision"]=="REVIEW" and not r["conceptual_order"] and r["gate_command_sent"] is False
    assert evaluate(p,scenario(intent="CLOSURE_REVIEW"),True,True,False)["decision"]=="DENIED"

def test_schedule_override_and_barrier_only():
    p=Policy(layout="MAIN_OUTSIDE",exceptions={"2026-11-24":"RESTRICTED"})
    assert evaluate(p,scenario(),True,False,False)["mode"]=="RESTRICTED"
    assert evaluate(p,scenario(),True,False,False)["decision"]=="DENIED"
    assert evaluate(Policy(layout="BARRIER_ONLY"),scenario(main_state="UNKNOWN"),True,False,False)["conceptual_order"]==["BARRIER"]
    with pytest.raises(ValueError):
        Policy(opening="20:00",closing="07:00")

def test_api_grants_are_time_limited_and_bound_to_plate(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"policy.db")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    monkeypatch.setenv("LPR_API_PORT","8000")
    monkeypatch.setenv("LPR_WEB_PORT","5173")
    with TestClient(app,client=("127.0.0.1",1234),base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/gate-policy").json()["policies"]["B1"]["layout"]=="UNCONFIGURED"
        v=client.post("/api/vehicles",json={"plate":"ABC1234","zones":"BOTH"}).json()
        assert client.put("/api/gate-policy/B1",json={"layout":"MAIN_OUTSIDE"}).status_code==200
        grant=f"/api/gate-policy/grants/{v['id']}/B1"
        assert client.put(grant,json={"main_access":True}).status_code==422
        assert client.put(grant,json={"main_access":True,"expires_on":"2026-12-31"}).status_code==200
        body={"vehicle_id":v["id"],"zone":"B1","scenario":scenario(main_state="CLOSED").model_dump(mode="json")}
        assert client.post("/api/gate-policy/simulate",json=body).json()["decision"]=="ELIGIBLE"
        body["scenario"]["at"]="2027-01-01T10:00:00+08:00"
        assert client.post("/api/gate-policy/simulate",json=body).json()["decision"]=="DENIED"
        body["scenario"]["at"]="2026-11-24T10:00:00+08:00"
        assert client.put(f"/api/vehicles/{v['id']}",json={"plate":"XYZ1234","zones":"BOTH"}).status_code==200
        assert client.post("/api/gate-policy/simulate",json=body).json()["decision"]=="DENIED"
        assert any(x["action"]=="GATE_PRIVILEGE_UPDATE" for x in client.get("/api/audit").json())


def test_gate_privileges_not_restored_by_plate_reassignment(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"policy.db")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    monkeypatch.setenv("LPR_API_PORT","8000")
    monkeypatch.setenv("LPR_WEB_PORT","5173")
    with TestClient(app,client=("127.0.0.1",1234),base_url="http://127.0.0.1:8000") as client:
        v=client.post("/api/vehicles",json={"plate":"ABC1234","zones":"BOTH"}).json()
        g=f"/api/gate-policy/grants/{v['id']}/B1"
        assert client.put(g,json={"main_access":True,"expires_on":"2026-12-31"}).status_code==200
        for plate in ("XYZ1234","ABC1234"):
            assert client.put(f"/api/vehicles/{v['id']}",json={"plate":plate}).status_code==200
        assert client.get("/api/gate-policy").json()["grants"]==[]

def test_policy_endpoints_admin_only(tmp_path,monkeypatch):
    from backend.app import accounts
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"roles.db")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","false")
    monkeypatch.setenv("LPR_SECURE_COOKIES","false")
    storage.init_db()
    accounts.create_user("adminuser","Test-Password-12345","ADMIN","test")
    accounts.create_user("operatoruser","Test-Password-12345","OPERATOR","test")
    with TestClient(app) as client:
        csrf=client.post("/api/login",json={"username":"operatoruser","password":"Test-Password-12345"}).json()["csrf"]
        assert client.get("/api/gate-policy").status_code==403
        assert client.put("/api/gate-policy/B1",headers={"x-csrf-token":csrf},json={"layout":"MAIN_OUTSIDE"}).status_code==403
