from datetime import datetime, timezone
from fastapi.testclient import TestClient
from backend.app import storage
from backend.app.api.main import app

def test_vehicle_metadata_and_soft_deactivation(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"isolated.db")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    with TestClient(app,base_url="http://localhost:8000",client=("127.0.0.1",50000)) as client:
        payload={"plate":"ABC1234","owner":"Synthetic","owner_kind":"EMPLOYEE","vehicle_kind":"CAR","restricted_access":True}
        created=client.post("/api/vehicles",json=payload)
        assert created.status_code==201,created.text
        vehicle=created.json()
        assert vehicle["restricted_access"] is True
        assert vehicle["owner_kind"]=="EMPLOYEE"
        storage.log_event("ABC1234","B1",.95)
        assert client.delete("/api/vehicles/"+str(vehicle["id"])).status_code==200
        retained=client.get("/api/vehicles").json()[0]
        assert retained["active"] is False and retained["restricted_access"] is False
        assert storage.decision("ABC1234","B1")=="DENIED"
        assert len(storage.rows("SELECT * FROM events"))==1
        assert storage.one("SELECT * FROM audit_log WHERE action='VEHICLE_DEACTIVATE'")["actor"]=="LOCAL_PILOT"

def test_indefinite_event_retention_default(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"retention.db")
    monkeypatch.delenv("LPR_RETENTION_DAYS",raising=False)
    storage.init_db()
    storage.log_event("ABC1234","B1",.95)
    storage.execute("UPDATE events SET occurred_at=?",("2000-01-01T00:00:00+00:00",))
    assert storage.purge_old_events()==0
    assert storage.event_retention_cutoff() is None
    assert len(storage.rows("SELECT * FROM events"))==1
    monkeypatch.setenv("LPR_RETENTION_DAYS","30")
    assert storage.purge_old_events()==1
