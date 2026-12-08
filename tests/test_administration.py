from datetime import datetime, timedelta, timezone
from io import BytesIO
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from backend.app import storage
from backend.app.api.main import app

PASSWORD="Named-Account-Test-123!"
BOOTSTRAP="Bootstrap-Test-Only-123!"
@pytest.fixture(autouse=True)
def setup(tmp_path,monkeypatch):
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","false")
    monkeypatch.setenv("LPR_ADMIN_PASSWORD",BOOTSTRAP)
    monkeypatch.setenv("LPR_SECURE_COOKIES","false")
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"admin.sqlite3")
    storage.init_db()

def login(client,username,password):
    response=client.post("/api/login",json={"username":username,"password":password})
    assert response.status_code==200,response.text
    return {"x-csrf-token":response.json()["csrf"]}

def test_named_accounts_permissions_revocation_and_last_admin():
    with TestClient(app) as client:
        headers=login(client,"admin",BOOTSTRAP)
        first=client.post("/api/users",headers=headers,json={"username":"facility.admin","password":PASSWORD,"role":"ADMIN"})
        assert first.status_code==201,first.text
        assert "password" not in first.text
        assert client.get("/api/me").status_code==401
        assert client.post("/api/login",json={"username":"admin","password":BOOTSTRAP}).status_code==401
        headers=login(client,"facility.admin",PASSWORD)
        admin=first.json()["id"]
        forbidden=client.put(f"/api/users/{admin}",headers=headers,json={"role":"VIEWER","active":True})
        assert forbidden.status_code==409
        created=client.post("/api/users",headers=headers,json={"username":"operator","password":PASSWORD,"role":"OPERATOR"})
        assert created.status_code==201,created.text
        operator=created.json()["id"]
        viewer=client.post("/api/users",headers=headers,json={"username":"viewer","password":PASSWORD,"role":"VIEWER"})
        assert viewer.status_code==201,viewer.text
        with TestClient(app) as other:
            operator_headers=login(other,"operator",PASSWORD)
            assert other.post("/api/vehicles",headers=operator_headers,json={"plate":"ABC1234"}).status_code==201
            assert other.post("/api/cameras",headers=operator_headers,json={"name":"test","zone":"B1","source":"0","enabled":False}).status_code==403
            assert other.get("/api/users").status_code==403
            headers=login(client,"facility.admin",PASSWORD)
            result=client.put(f"/api/users/{operator}",headers=headers,json={"role":"OPERATOR","active":False})
            assert result.status_code==200,result.text
            assert other.get("/api/me").status_code==401
        with TestClient(app) as other:
            viewer_headers=login(other,"viewer",PASSWORD)
            assert other.get("/api/history").status_code==200
            assert other.post("/api/vehicles",headers=viewer_headers,json={"plate":"ZZZ9999"}).status_code==403
            assert other.get("/api/history/export.xlsx").status_code==403
        headers=login(client,"facility.admin",PASSWORD)
        audit=client.get("/api/audit").json()
        assert any(x["action"]=="USER_CREATE" for x in audit)
        assert any(x["actor"]=="operator" and x["action"]=="POST" and x["target"]=="/api/vehicles" and x["status"]==201 for x in audit)
        assert PASSWORD not in str(audit)
        hashed=storage.one("SELECT password_hash FROM users WHERE id=?",(admin,))["password_hash"]
        assert hashed!=PASSWORD and ":" in hashed

def test_filtered_excel_pagination_taipei_date_formula_safe():
    # A recent Taiwan local day boundary, within the retained history window.
    now=datetime.now(timezone.utc)
    taipei=timezone(timedelta(hours=8))
    day=now.astimezone(taipei).date()-timedelta(days=1)
    start=datetime.combine(day,datetime.min.time(),taipei).astimezone(timezone.utc)
    camera=storage.execute("INSERT INTO cameras(name,zone,source,enabled,created_at) VALUES(?,?,?,?,?)",
        ("=1+1","B1","0",0,storage.utcnow()))
    for i,(plate,zone,kind,at) in enumerate([
        ("ABC1234","B1","CAMERA",start),
        ("ABC5678","B1","CAMERA",start+timedelta(hours=23)),
        ("ABC9999","B1","CAMERA",start+timedelta(days=1)),
        ("ABC4444","FRONT","CAMERA",start),
        ("ABC5555","B1","TEST",start),
    ]):
        storage.execute("INSERT INTO events(plate,camera_id,zone,direction,decision,confidence,source_kind,occurred_at) VALUES(?,?,?,?,?,?,?,?)",
            (plate,camera,zone,"ENTRY","DENIED",.93,kind,at.isoformat(timespec="seconds")))
    with TestClient(app) as client:
        login(client,"admin",BOOTSTRAP)
        params={"plate":"ABC","zone":"B1","source_kind":"CAMERA","start":day.isoformat(),"end":day.isoformat()}
        r=client.get("/api/history",params={**params,"limit":1,"offset":1})
        assert r.status_code==200,r.text
        assert r.json()["total"]==2 and len(r.json()["items"])==1
        assert r.json()["items"][0]["plate"]=="ABC1234"
        exported=client.get("/api/history/export.xlsx",params=params)
        assert exported.status_code==200,exported.text[:200]
        book=load_workbook(BytesIO(exported.content))
        sheet=book["Access events"]
        assert sheet.max_row==3
        assert sheet["I2"].data_type=="s" and sheet["I2"].value=="=1+1"
        assert sheet["B3"].value.date()==day
        assert client.get("/api/history",params={"start":"2026-01-02","end":"2026-01-01"}).status_code==422

def test_local_pilot_can_create_named_admin(monkeypatch):
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    with TestClient(app,client=("127.0.0.1",12345),base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/me").json()["role"]=="ADMIN"
        resp=client.post("/api/users",json={"username":"facility","password":PASSWORD,"role":"ADMIN"})
        assert resp.status_code==201,resp.text
        assert client.get("/api/audit").json()[0]["actor"]=="LOCAL_PILOT"

def test_validation_does_not_echo_password_or_camera_source():
    with TestClient(app) as client:
        headers=login(client,"admin",BOOTSTRAP)
        invalid=client.post("/api/users",headers=headers,json={
            "username":"bad username","password":"short-secret","role":"ADMIN"})
        assert invalid.status_code==422
        assert "short-secret" not in invalid.text
        invalid=client.post("/api/cameras",headers=headers,json={
            "name":"Test","zone":"B1","source":"invalid://user:camera-secret@host"})
        assert invalid.status_code==422
        assert "camera-secret" not in invalid.text
