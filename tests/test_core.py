from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend import storage
from backend.main import app
from backend.recognition import is_valid_plate, normalize_plate


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setenv("LPR_ADMIN_PASSWORD", "A-unique-test-password-for-CI")
    monkeypatch.setattr(storage, "DB_PATH", tmp_path / "test.sqlite3")
    storage.init_db()
    yield


def test_plate_normalization_and_validation():
    assert normalize_plate(" abc-1234 ") == "ABC1234"
    assert is_valid_plate("ABC-1234")
    assert is_valid_plate("1234-AB")
    assert not is_valid_plate("unknown")
    assert not is_valid_plate("AA-12")


def test_authorization_respects_zone_expiration_and_active():
    storage.execute(
        "INSERT INTO vehicles (plate,owner,zones,active,expires_on,created_at) VALUES (?,?,?,?,?,?)",
        ("ABC1234", "Test", "B1", 1, None, storage.utcnow()),
    )
    assert storage.decision("ABC1234", "B1") == "AUTHORIZED"
    assert storage.decision("ABC1234", "FRONT") == "DENIED"
    assert storage.decision("ZZZ9999", "B1") == "DENIED"
    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    storage.execute("UPDATE vehicles SET expires_on=? WHERE plate=?", (yesterday, "ABC1234"))
    assert storage.decision("ABC1234", "B1") == "DENIED"


def test_retention_purges_old_events(monkeypatch):
    monkeypatch.setenv("LPR_RETENTION_DAYS", "30")
    past = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat(timespec="seconds")
    storage.execute(
        "INSERT INTO events(plate,zone,decision,confidence,source_kind,occurred_at) VALUES(?,?,?,?,?,?)",
        ("ABC1234", "B1", "DENIED", .93, "TEST", past),
    )
    assert storage.purge_old_events() == 1
    assert storage.rows("SELECT * FROM events") == []


def test_login_csrf_vehicle_registration_and_decisions():
    with TestClient(app) as client:
        assert client.get("/api/vehicles").status_code == 401
        assert client.post("/api/login", json={"password": "bad-password"}).status_code == 401
        login = client.post("/api/login", json={"password": "A-unique-test-password-for-CI"})
        assert login.status_code == 200
        csrf = login.json()["csrf"]
        payload = {"plate": "ABC-1234", "owner": "Facilities", "zones": "B1", "active": True}
        assert client.post("/api/vehicles", json=payload).status_code == 403
        headers = {"x-csrf-token": csrf}
        response = client.post("/api/vehicles", headers=headers, json=payload)
        assert response.status_code == 201, response.text
        assert response.json()["plate"] == "ABC1234"
        assert client.post("/api/vehicles", headers=headers, json=payload).status_code == 409
        authorized = client.post("/api/decisions/preview", headers=headers,
                                 json={"plate": "ABC-1234", "zone": "B1"})
        assert authorized.json()["decision"] == "AUTHORIZED"
        assert authorized.json()["gate_command_sent"] is False
        denied = client.post("/api/decisions/preview", headers=headers,
                             json={"plate": "ABC-1234", "zone": "FRONT"})
        assert denied.json()["decision"] == "DENIED"
        overview = client.get("/api/overview").json()
        assert overview["registered_vehicles"] == 1
        assert overview["events_24h"] == 0
        assert overview["mode"] == "OBSERVE_ONLY"
        assert client.post("/api/logout", headers=headers).status_code == 200
        assert client.get("/api/vehicles").status_code == 401


def test_camera_source_is_masked_and_disabled_cameras_do_not_open():
    with TestClient(app) as client:
        csrf = client.post("/api/login", json={"password": "A-unique-test-password-for-CI"}).json()["csrf"]
        headers = {"x-csrf-token": csrf}
        camera = client.post("/api/cameras", headers=headers,
                             json={"name": "Test IP", "zone": "B1",
                                   "source": "rtsp://username:secret@192.168.1.100/live",
                                   "enabled": False})
        assert camera.status_code == 201, camera.text
        result = camera.json()
        assert "source" not in result
        assert "secret" not in str(result)
        assert result["status"] == "DISABLED"
        assert result["source_label"] == "RTSP • 192.168.1.100"
        assert client.get("/api/cameras").json()[0]["id"] == result["id"]
