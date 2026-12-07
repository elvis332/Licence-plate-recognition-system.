from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend.app.sql_api import build_router,VerifiedIdentity

class Repo:
    def __init__(self):
        self.roles={"admin":"ADMIN","query":"QUERY"}
        self.writes=[]
    def role(self,uid):return self.roles.get(uid)
    def vehicles(self,uid):return [{"plate":"ABC1234"}]
    def save_vehicle(self,uid,data,ident=None):
        self.writes.append((uid,data,ident))
        return {"id":1,**data}
    def assign_role(self,actor,uid,role):
        self.writes.append((actor,uid,role))
    def recent_events(self,uid,limit):return []
class EMS:
    # Test-only identity mapping; no implementation of real EMS authentication.
    def verify(self,request):
        uid={"test-admin":"admin","test-query":"query","test-denied":"denied"}.get(request.cookies.get("fake-session"))
        return VerifiedIdentity(uid,"test-csrf") if uid else None
    def user_exists(self,uid):return uid in ("admin","query","new-user")
def client(repo,provider=None):
    app=FastAPI()
    app.include_router(build_router(repo,provider))
    return TestClient(app)

def test_unconfigured_identity_is_fail_closed():
    repo=Repo()
    c=client(repo)
    assert c.get("/api/vehicles",headers={"x-user-id":"admin","authorization":"Bearer admin"}).status_code==401
    assert not repo.writes

def test_permissions_csrf_and_revocation():
    repo=Repo()
    c=client(repo,EMS())
    payload={"plate":"ABC1234","owner":"Synthetic","owner_kind":"EMPLOYEE","vehicle_kind":"CAR"}
    c.cookies.set("fake-session","test-denied")
    assert c.get("/api/vehicles").status_code==403
    c.cookies.set("fake-session","test-query")
    assert c.get("/api/vehicles").status_code==200
    assert c.post("/api/vehicles",json=payload,headers={"x-csrf-token":"test-csrf"}).status_code==403
    c.cookies.set("fake-session","test-admin")
    assert c.post("/api/vehicles",json=payload).status_code==403
    headers={"x-csrf-token":"test-csrf"}
    assert c.post("/api/vehicles",json=payload,headers=headers).status_code==201
    assert c.put("/api/permissions/missing",json={"role":"QUERY"},headers=headers).status_code==404
    assert c.put("/api/permissions/new-user",json={"role":"QUERY"},headers=headers).status_code==200
    repo.roles.pop("admin")
    assert c.get("/api/vehicles").status_code==403
    assert len(repo.writes)==2
