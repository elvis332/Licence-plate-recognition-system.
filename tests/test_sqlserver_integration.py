"""Disposable SQL Server integration; opt-in exclusively in CI, never factory DB."""
import os
from datetime import datetime
from pathlib import Path
import uuid
import pytest

@pytest.mark.skipif(os.getenv("LPR_DISPOSABLE_SQL_TEST")!="1",reason="isolated SQL Server CI only")
def test_sqlserver_migrations_and_repository():
    import pyodbc
    from backend.app.sqlserver import SQLServerRepository
    password=os.environ["LPR_SQL_TEST_PASSWORD"]
    # Deliberately hard-coded loopback port, not a production connection string.
    prefix="DRIVER={ODBC Driver 18 for SQL Server};SERVER=127.0.0.1,14339;UID=sa;PWD="+password+";Encrypt=yes;TrustServerCertificate=yes;"
    master=pyodbc.connect(prefix+"DATABASE=master",autocommit=True,timeout=5)
    try:
        assert master.cursor().execute("SELECT DB_ID('SanderLPR')").fetchone()[0] is None
        master.cursor().execute("CREATE DATABASE SanderLPR")
    finally:
        master.close()
    connect=lambda:pyodbc.connect(prefix+"DATABASE=SanderLPR",autocommit=False,timeout=5)
    setup=pyodbc.connect(prefix+"DATABASE=SanderLPR",autocommit=True,timeout=5)
    try:
        # Apply both migrations twice to check idempotency.
        for _ in range(2):
            for path in sorted((Path(__file__).resolve().parents[1]/"sql").glob("*.sql")):
                cur=setup.cursor()
                cur.execute(path.read_text())
                while cur.nextset():
                    pass
                cur.close()
        cur=setup.cursor()
        cur.execute("INSERT dbo.lpr_permissions(ems_user_id,role,assigned_by) VALUES('test-admin','ADMIN','test-bootstrap')")
        front=cur.execute("INSERT dbo.cameras(access_point_id,name,source_secret_ref,direction,enabled) OUTPUT INSERTED.id VALUES('FRONT','Synthetic','fake-secret-ref','ENTRY',1)").fetchone()[0]
        b1=cur.execute("INSERT dbo.cameras(access_point_id,name,source_secret_ref,direction,enabled) OUTPUT INSERTED.id VALUES('B1_CAR','Synthetic','fake-secret-ref','ENTRY',1)").fetchone()[0]
    finally:
        setup.close()
    repo=SQLServerRepository(connect)
    assert repo.readiness()=={"schema_version":5,"ready":True}
    assert repo.role("missing") is None
    with pytest.raises(PermissionError):
        repo.vehicles("missing")
    vehicle={"plate":"ABC-1234","owner":"Synthetic","owner_kind":"EMPLOYEE","vehicle_kind":"CAR","active":True,"restricted_access":False}
    saved=repo.save_vehicle("test-admin",vehicle)
    assert saved["plate"]=="ABC1234"
    repo.assign_role("test-admin","test-query","QUERY")
    assert repo.role("test-query")=="QUERY"
    assert repo.vehicles("test-query")[0]["id"]==saved["id"]
    with pytest.raises(PermissionError):
        repo.deactivate_vehicle("test-query",saved["id"])
    at=datetime.fromisoformat("2026-12-07T19:00:00+08:00")
    obs=uuid.uuid4()
    first=repo.record_observation(obs,front,"ABC1234",.95,at)
    assert first["decision"]=="AUTHORIZED"
    assert repo.record_observation(obs,front,"ABC1234",.95,at)["id"]==first["id"]
    assert repo.record_observation(uuid.uuid4(),front,"ABC1235",.95,at)["decision"]=="DENIED"
    assert repo.record_observation(uuid.uuid4(),b1,"ABC1234",.95,at)["decision"]=="UNVERIFIED"
    repo.save_schedule("test-admin","B1_CAR",{"enabled":True})
    assert repo.record_observation(uuid.uuid4(),b1,"ABC1234",.95,at)["decision"]=="DENIED"
    repo.save_vehicle("test-admin",{**vehicle,"restricted_access":True},saved["id"])
    assert repo.record_observation(uuid.uuid4(),b1,"ABC1234",.95,at)["decision"]=="AUTHORIZED"
    repo.deactivate_vehicle("test-admin",saved["id"])
    assert repo.record_observation(uuid.uuid4(),front,"ABC1234",.95,at)["decision"]=="DENIED"
    events=repo.recent_events("test-query")
    assert len(events)==6 and all("crop_relative_path" not in e for e in events)

    # Same real SQL repository exercised through the management API with a
    # synthetic identity provider. No actual EMS credentials or sessions.
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from backend.app.sql_api import build_router,VerifiedIdentity
    class SyntheticEMS:
        def verify(self,request):
            uid={"admin":"test-admin","query":"test-query"}.get(request.cookies.get("ci-session"))
            return VerifiedIdentity(uid,"ci-csrf") if uid else None
        def user_exists(self,uid):
            return uid in ("test-admin","test-query")
    app=FastAPI()
    app.include_router(build_router(repo,SyntheticEMS()))
    with TestClient(app) as client:
        assert client.get("/api/history").status_code==401
        client.cookies.set("ci-session","query")
        history=client.get("/api/history",params={"zone":"B1","plate":"ABC1234"})
        assert history.status_code==200,history.text
        assert history.json()["total"]==3
        result=client.get("/api/history/export.xlsx")
        assert result.status_code==200 and result.content.startswith(b"PK")
        assert all("source_secret_ref" not in c for c in client.get("/api/cameras").json())
        camera={"zone":"B1_MOTO","name":"Synthetic moto","source_secret_ref":"bench-moto"}
        headers={"x-csrf-token":"ci-csrf"}
        assert client.post("/api/cameras",json=camera,headers=headers).status_code==403
        client.cookies.set("ci-session","admin")
        created=client.post("/api/cameras",json=camera,headers=headers)
        assert created.status_code==201,created.text
        ident=created.json()["id"]
        assert client.delete(f"/api/cameras/{ident}",headers=headers).status_code==200
        assert any(c["id"]==ident and not c["enabled"] for c in client.get("/api/cameras").json())

        from datetime import timezone
        at=datetime.now(timezone.utc)
        unknown=repo.record_observation(uuid.uuid4(),front,"XYZ5678",.95,at)
        assert unknown["decision"]=="DENIED"
        requests=client.get("/api/visitors").json()["requests"]
        rid=next(r["id"] for r in requests if r["plate"]=="XYZ5678")
        approved=client.post(f"/api/visitors/requests/{rid}/approve",json={"host":"Reception","category":"TAXI"},headers=headers)
        assert approved.status_code==200,approved.text
        pid=approved.json()["permit_id"]
        assert repo.record_observation(uuid.uuid4(),front,"XYZ5678",.95,at)["decision"] in ("DENIED","AUTHORIZED")
        assert repo.record_observation(uuid.uuid4(),front,"XYZ5678",.95,datetime.now(timezone.utc))["decision"]=="AUTHORIZED"
        assert repo.record_observation(uuid.uuid4(),b1,"XYZ5678",.95,datetime.now(timezone.utc))["decision"]=="DENIED"
        assert client.post(f"/api/visitors/permits/{pid}/revoke",headers=headers).status_code==200
        assert repo.record_observation(uuid.uuid4(),front,"XYZ5678",.95,datetime.now(timezone.utc))["decision"]=="DENIED"
        client.cookies.set("ci-session","query")
        assert client.get("/api/visitors").status_code==403

        client.cookies.set("ci-session","admin")
        assert client.get("/api/retention").json()=={"event_days":None,"crop_days":180}
        assert client.put("/api/retention",json={"crop_days":1,"event_days":None},headers=headers).status_code==200
        old=datetime.fromisoformat("2026-01-01T00:00:00+00:00")
        name="a"*32+".jpg"
        repo.record_observation(uuid.uuid4(),front,"OLD1234",.95,old,name)
        removed=[]
        assert repo.purge_retention(removed.append)["crops"]>=1
        assert name in removed
        assert all(r["source_secret_ref"] for r in repo.recognition_config())

        assert client.get("/api/overview").status_code==200
        assert len(client.get("/api/access-points").json())==3
        assert client.get("/api/history",params={"source_kind":"TEST"}).json()["total"]==0
        # Moving a camera must not rewrite historical lane attribution.
        changed=repo.save_camera("test-admin",{"zone":"B1_MOTO","name":"Moved","direction":"ENTRY","enabled":True,
              "source_secret_ref":None,"roi_left":0,"roi_top":0,"roi_width":100,"roi_height":100},front)
        assert changed["id"]==front
        assert repo.event_history("test-admin",{"zone":"FRONT"})["total"]>0

        from backend.app.sql_host import create_management_app
        management=create_management_app(repo,SyntheticEMS(),ems_login_path="/ems/login")
        with TestClient(management) as browser:
            assert browser.get("/api/public-config").json()["identity"]=="EMS"
            assert browser.get("/api/vehicles").status_code==401
            assert browser.post("/api/login",json={"username":"admin","password":"test"}).status_code==404
            browser.cookies.set("ci-session","admin")
            assert browser.get("/api/overview").status_code==200
            assert len(browser.get("/api/access-points").json())==3

        repo.sync_alerts({"camera:1:OFFLINE":"critical"})
        repo.sync_alerts({"camera:1:OFFLINE":"critical"})
        alerts=repo.alarms("test-admin")
        assert len(alerts)==1 and not alerts[0]["cleared_at"]
        repo.acknowledge_alarm("test-admin",alerts[0]["id"])
        assert repo.alarms("test-admin")[0]["acknowledged_by"]=="test-admin"
        repo.sync_alerts({})
        assert repo.alarms("test-admin")[0]["cleared_at"]
        repo.sync_alerts({"camera:1:OFFLINE":"critical"})
        assert len(repo.alarms("test-admin"))==2

    if os.getenv("LPR_SQL_BROWSER_TEST")=="1":
        # End-to-end React + real SQL; synthetic cookie only within isolated CI.
        import socket
        import threading
        import time
        import uvicorn
        from playwright.sync_api import sync_playwright,expect
        dist=Path(__file__).resolve().parents[1]/"frontend/dist"
        app=create_management_app(repo,SyntheticEMS(),ems_login_path="/ems/login",dist=dist)
        sock=socket.socket()
        sock.bind(("127.0.0.1",0))
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False))
        thread=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True)
        thread.start()
        try:
            deadline=time.monotonic()+10
            while not server.started and time.monotonic()<deadline:time.sleep(.05)
            assert server.started
            url=f"http://127.0.0.1:{port}"
            with sync_playwright() as pw:
                browser=pw.chromium.launch()
                context=browser.new_context()
                page=context.new_page()
                errors=[]
                page.on("pageerror",lambda e:errors.append(str(e)))
                page.goto(url)
                expect(page.get_by_role("heading",name="EMS sign-in required")).to_be_visible()
                assert page.locator('input[type=password]').count()==0
                context.add_cookies([{"name":"ci-session","value":"admin","url":url}])
                page.reload()
                expect(page.get_by_role("heading",name="Access Control Center",exact=True)).to_be_visible()
                nav=page.get_by_role("navigation",name="Navigation")
                nav.get_by_role("button",name="Accounts & audit",exact=True).click()
                expect(page.get_by_role("heading",name="LPR permissions")).to_be_visible()
                expect(page.get_by_role("heading",name="Retention policy")).to_be_visible()
                nav.get_by_role("button",name="System Health",exact=True).click()
                expect(page.get_by_role("heading",name="Operational alarm centre")).to_be_visible()
                nav.get_by_role("button",name="Cameras",exact=True).click()
                page.get_by_role("button",name="Add camera",exact=True).first.click()
                expect(page.get_by_label("IT camera secret reference",exact=False)).to_be_visible()
                page.keyboard.press("Escape")
                assert not errors,errors
                context.clear_cookies()
                context.add_cookies([{"name":"ci-session","value":"query","url":url}])
                page.reload()
                expect(page.get_by_role("heading",name="Access Control Center",exact=True)).to_be_visible()
                expect(nav.get_by_role("button",name="Accounts & audit",exact=True)).to_have_count(0)
                context.close()
                browser.close()
        finally:
            server.should_exit=True
            thread.join(10)
            sock.close()
