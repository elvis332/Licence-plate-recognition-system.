from datetime import timedelta
from backend.app import storage,visitors as v
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.api.routes import visitors
from backend.app.api.security import require_operator,require_admin

@pytest.fixture
def setup(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"visitor.db")
    storage.init_db()
    camera=storage.execute("INSERT INTO cameras(name,zone,direction,source,created_at) VALUES('Test','FRONT','ENTRY','0',?)",(storage.utcnow(),))
    app=FastAPI()
    app.include_router(visitors.router)
    app.dependency_overrides[require_operator]=lambda:(0,"csrf","test-admin","ADMIN",1)
    app.dependency_overrides[require_admin]=lambda:(0,"csrf","test-admin","ADMIN",1)
    return TestClient(app),camera

def test_unknown_request_approval_expiry_and_revoke(setup):
    c,cam=setup
    assert storage.log_event("ABC1234","FRONT",.95,cam,direction="ENTRY")["decision"]=="DENIED"
    storage.log_event("ABC1234","FRONT",.95,cam,direction="ENTRY")
    requests=c.get("/api/visitors").json()["requests"]
    assert len(requests)==1 and requests[0]["status"]=="PENDING"
    rid=requests[0]["id"]
    approved=c.post(f"/api/visitors/requests/{rid}/approve",json={"host":"Reception","category":"TAXI","minutes":15})
    assert approved.status_code==200,approved.text
    assert c.post(f"/api/visitors/requests/{rid}/approve",json={"host":"Reception"}).status_code==409
    pid=approved.json()["permit_id"]
    assert storage.decision("ABC1234","FRONT")=="AUTHORIZED"
    assert storage.decision("ABC1234","B1")=="DENIED"
    assert c.post(f"/api/visitors/permits/{pid}/revoke").status_code==200
    assert storage.decision("ABC1234","FRONT")=="DENIED"

def test_test_image_and_exit_do_not_enqueue(setup):
    c,cam=setup
    storage.log_event("ABC1234","FRONT",.95,None,"TEST","ENTRY")
    storage.log_event("DEF1234","FRONT",.95,cam,direction="EXIT")
    assert c.get("/api/visitors").json()["requests"]==[]

def test_parking_limit_and_permanent_registry_precedence(setup):
    c,cam=setup
    at=v.now()
    payload={"plate":"ABC1234","category":"GUEST","host":"Sales","b1":True,"starts_at":v.stamp(at),"ends_at":v.stamp(at+timedelta(hours=2))}
    assert c.post("/api/visitors/permits",json=payload).status_code==422
    assert c.put("/api/visitors/parking/CAR",json={"capacity":1}).status_code==200
    assert c.post("/api/visitors/permits",json=payload).status_code==201
    assert c.post("/api/visitors/permits",json={**payload,"plate":"DEF1234"}).status_code==422
    storage.execute("INSERT INTO vehicles(plate,owner,zones,active,created_at) VALUES('ABC1234','Former','BOTH',0,?)",(storage.utcnow(),))
    assert storage.decision("ABC1234","FRONT")=="DENIED"
    assert c.post("/api/visitors/intercom",json={"plate":"ABC1234"}).status_code==409

def test_operator_cannot_approve_b1(setup):
    c,cam=setup
    c.app.dependency_overrides[require_operator]=lambda:(0,"csrf","operator","OPERATOR",1)
    rid=c.post("/api/visitors/intercom",json={"plate":"ABC1234"}).json()["id"]
    assert c.post(f"/api/visitors/requests/{rid}/approve",json={"host":"Reception","category":"GUEST","b1":True}).status_code==403
