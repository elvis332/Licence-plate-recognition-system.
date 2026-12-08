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

def test_expired_request_cannot_be_approved_and_denied_requests_are_not_replayed(setup):
    c,cam=setup
    storage.log_event("ABC1234","FRONT",.95,cam,direction="ENTRY")
    rid=c.get("/api/visitors").json()["requests"][0]["id"]
    storage.execute("UPDATE visitor_requests SET expires_at=? WHERE id=?",(v.stamp(v.now()-timedelta(seconds=1)),rid))
    assert c.post(f"/api/visitors/requests/{rid}/approve",json={"host":"Reception"}).status_code==409
    assert c.get("/api/visitors/pending-count").json()["pending"]==0
    rid=c.post("/api/visitors/intercom",json={"plate":"ABC1234"}).json()["id"]
    assert c.post(f"/api/visitors/requests/{rid}/deny",json={"reason":"Unverified host"}).status_code==200
    storage.log_event("ABC1234","FRONT",.95,cam,direction="ENTRY")
    assert c.get("/api/visitors/pending-count").json()["pending"]==0

def test_expired_permission_and_taxi_b1_rejected(setup):
    c,cam=setup
    at=v.now()
    payload={"plate":"ABC1234","category":"TAXI","host":"Reception","b1":True,"starts_at":v.stamp(at),"ends_at":v.stamp(at+timedelta(hours=2))}
    assert c.put("/api/visitors/parking/CAR",json={"capacity":10}).status_code==200
    assert c.post("/api/visitors/permits",json=payload).status_code==422
    pid=c.post("/api/visitors/permits",json={**payload,"b1":False}).json()["id"]
    assert storage.visitor_permit_token("ABC1234")==pid
    storage.execute("UPDATE visitor_permits SET ends_at=? WHERE id=?",(v.stamp(v.now()-timedelta(seconds=1)),pid))
    assert storage.visitor_permit_token("ABC1234") is None
    assert storage.decision("ABC1234","FRONT")=="DENIED"

def test_b1_guest_schedule_unverified_until_configured(setup):
    c,cam=setup
    at=v.now()
    payload={"plate":"ABC1234","category":"GUEST","host":"Reception","b1":True,"starts_at":v.stamp(at),"ends_at":v.stamp(at+timedelta(hours=2))}
    assert c.put("/api/visitors/parking/CAR",json={"capacity":1}).status_code==200
    assert c.post("/api/visitors/permits",json=payload).status_code==201
    assert storage.decision("ABC1234","B1")=="UNVERIFIED"
    from backend.app.lane_policy import WorkSchedule
    local=at.astimezone(__import__('backend.app.lane_policy',fromlist=['TAIPEI']).TAIPEI)
    if local.hour==23 and local.minute==59: pytest.skip("midnight boundary")
    cfg=WorkSchedule(enabled=True,opening="00:00",closing="23:59:59",weekdays=list(range(7)))
    storage.execute("INSERT INTO lane_schedules(lane_id,settings) VALUES(?,?)",("B1_CAR",cfg.model_dump_json()))
    assert storage.decision("ABC1234","B1")=="AUTHORIZED"
