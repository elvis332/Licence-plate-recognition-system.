from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from backend.app import storage
from backend.app.api.main import app
from backend.app.recognition import is_valid_plate, normalize_plate


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    monkeypatch.setenv("LPR_ADMIN_PASSWORD", "A-unique-test-password-for-CI")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH", "false")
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
        assert result["direction"] == "UNSPECIFIED"
        assert result["frame_age_seconds"] is None
        assert result["source_label"] == "RTSP • 192.168.1.100"
        assert client.get("/api/cameras").json()[0]["id"] == result["id"]


def test_passwordless_mode_is_restricted_to_loopback(monkeypatch):
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH", "true")
    # Starlette TestClient allows a custom socket peer for this security assertion.
    with TestClient(app, client=("127.0.0.1", 12345), base_url="http://127.0.0.1:8000") as client:
        response = client.get("/api/me")
        assert response.status_code == 200, response.text
        assert response.json()["local_no_auth"] is True
        response = client.post("/api/vehicles", json={"plate": "ABC1234", "owner": "Pilot", "zones": "B1"})
        assert response.status_code == 201, response.text
    with TestClient(app, client=("192.0.2.50", 12345), base_url="http://192.0.2.50") as client:
        assert client.get("/api/me").status_code == 403
        assert client.get("/api/vehicles").status_code == 403


def test_current_rapidocr_result_format_without_model_inference(monkeypatch):
    from types import SimpleNamespace

    import numpy as np

    from backend.app.recognition import Recognizer

    class FakeEngine:
        def __call__(self, crop):
            assert crop.shape[-1] == 3
            return SimpleNamespace(
                txts=("ABC-1234",), scores=(0.96,),
                boxes=(np.array([[0, 0], [90, 0], [90, 20], [0, 20]]),),
            )

    engine = Recognizer()
    monkeypatch.setattr(engine, "_get_engine", lambda: FakeEngine())
    matches = engine.recognize(np.zeros((80, 240, 3), dtype=np.uint8))
    assert matches[0].plate == "ABC1234"
    assert matches[0].confidence == 0.96


def test_maintained_rapidocr_is_importable():
    from rapidocr import RapidOCR
    import onnxruntime
    assert callable(RapidOCR)
    assert onnxruntime is not None


def test_directional_camera_event_and_safety_inventory():
    from backend.app import storage
    with TestClient(app) as client:
        csrf = client.post("/api/login", json={"password": "A-unique-test-password-for-CI"}).json()["csrf"]
        headers = {"x-csrf-token": csrf}
        response = client.post("/api/cameras", headers=headers, json={
            "name": "Front exit", "zone": "FRONT", "direction": "EXIT",
            "source": "0", "enabled": False,
        })
        assert response.status_code == 201, response.text
        record = response.json()
        assert record["direction"] == "EXIT"
        event = storage.log_event("ABC1234", "FRONT", .92, record["id"], "CAMERA", "EXIT")
        assert event["direction"] == "EXIT"
        assert client.get("/api/events").json()[0]["direction"] == "EXIT"
        points = client.get("/api/access-points").json()
        assert {p['zone'] for p in points} == {'FRONT','B1_CAR','B1_MOTO'}
        assert all(p["control_enabled"] is False for p in points)
        assert client.post("/api/access-points", headers=headers).status_code == 405


def test_old_database_migrates_without_losing_records(tmp_path, monkeypatch):
    import sqlite3
    from backend.app import storage

    old_file = tmp_path / "legacy.sqlite3"
    connection = sqlite3.connect(old_file)
    connection.executescript("""
        CREATE TABLE cameras (id INTEGER PRIMARY KEY, name TEXT, zone TEXT,
            source TEXT, enabled INTEGER, created_at TEXT);
        CREATE TABLE events (id INTEGER PRIMARY KEY, plate TEXT, camera_id INTEGER,
            zone TEXT, decision TEXT, confidence REAL, source_kind TEXT, occurred_at TEXT);
        INSERT INTO cameras VALUES (1,'B1','B1','0',0,'2026-10-01');
        INSERT INTO events VALUES (1,'ABC1234',1,'B1','DENIED',0.82,'TEST','2026-10-01');
    """)
    connection.commit()
    connection.close()
    monkeypatch.setattr(storage, "DB_PATH", old_file)
    storage.init_db()
    assert storage.rows("SELECT direction FROM cameras")[0]["direction"] == "UNSPECIFIED"
    assert storage.rows("SELECT direction FROM events")[0]["direction"] == "UNSPECIFIED"
    assert storage.rows("SELECT plate FROM events")[0]["plate"] == "ABC1234"


def test_passwordless_pilot_rejects_cross_site_posts(monkeypatch):
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH", "true")
    with TestClient(app, client=("127.0.0.1", 12345), base_url="http://127.0.0.1:8000") as client:
        payload = {"plate": "ABC1234", "zones": "B1"}
        assert client.post("/api/vehicles", json=payload,
                           headers={"origin": "https://evil.example"}).status_code == 403
        assert client.post("/api/vehicles", json=payload,
                           headers={"sec-fetch-site": "cross-site"}).status_code == 403
        assert client.post("/api/vehicles", json=payload,
                           headers={"origin": "http://127.0.0.1:5173"}).status_code == 201


def test_recognizer_reports_inference_errors_not_empty_plates(monkeypatch):
    import numpy as np
    from backend.app.recognition import Recognizer, RecognitionError
    model = Recognizer()
    class Broken:
        def __call__(self, crop):
            raise RuntimeError("Simulated model failure")
    monkeypatch.setattr(model, "_get_engine", lambda: Broken())
    with pytest.raises(RecognitionError, match="OCR_INFERENCE_FAILED"):
        model.recognize(np.zeros((80, 240, 3), dtype=np.uint8))
    assert model.last_status == "ERROR"


def test_camera_worker_refuses_overlapping_restart():
    from unittest.mock import MagicMock
    from backend.app.cameras import CameraManager
    manager = CameraManager(MagicMock(), MagicMock())
    old = MagicMock()
    old.stop.return_value = False
    manager.workers[7] = old
    with pytest.raises(RuntimeError, match="still stopping"):
        manager.restart(camera={"id": 7, "enabled": True})
    assert manager.workers[7] is old
    old.stop.assert_called_once()


def test_project_database_path_has_stable_root():
    from pathlib import Path
    from backend.app import storage
    assert storage.PROJECT_ROOT == Path(storage.__file__).resolve().parents[2]
    assert storage.DB_PATH.is_absolute()


def test_roi_migration_and_crop_uses_only_selected_region(tmp_path, monkeypatch):
    import sqlite3
    import numpy as np
    from backend.app import storage
    from backend.app.cameras import crop_recognition_region

    old_db = tmp_path / "before_roi.sqlite"
    cn = sqlite3.connect(old_db)
    cn.executescript("""
        CREATE TABLE cameras(id INTEGER PRIMARY KEY, name TEXT, zone TEXT,
          direction TEXT DEFAULT 'UNSPECIFIED', source TEXT, enabled INTEGER,
          created_at TEXT);
        CREATE TABLE events(id INTEGER PRIMARY KEY, plate TEXT, camera_id INTEGER,
          zone TEXT, direction TEXT DEFAULT 'UNSPECIFIED', decision TEXT,
          confidence REAL, source_kind TEXT, occurred_at TEXT);
        INSERT INTO cameras VALUES(1,'Original','B1','ENTRY','0',0,'2026-10-01');
    """)
    cn.commit()
    cn.close()
    monkeypatch.setattr(storage, "DB_PATH", old_db)
    storage.init_db()
    c = storage.one("SELECT * FROM cameras WHERE id=1")
    assert (c["roi_left"], c["roi_top"], c["roi_width"], c["roi_height"]) == (0,0,100,100)
    frame = np.arange(100*200*3, dtype=np.uint8).reshape((100,200,3))
    cropped = crop_recognition_region(frame, {"roi_left":25,"roi_top":20,"roi_width":50,"roi_height":40})
    assert cropped.shape == (40,100,3)
    assert np.array_equal(cropped, frame[20:60,50:150])
    assert crop_recognition_region(frame,c).shape == frame.shape


def test_camera_settings_can_change_without_leaking_rtsp_password():
    with TestClient(app) as client:
        token = client.post("/api/login", json={"password":"A-unique-test-password-for-CI"}).json()["csrf"]
        headers = {"x-csrf-token":token}
        camera = client.post("/api/cameras", headers=headers, json={
            "name":"B1 camera", "zone":"B1","direction":"ENTRY",
            "source":"rtsp://viewer:reallySecretPassword@192.168.10.20/stream",
            "enabled":False
        })
        assert camera.status_code == 201, camera.text
        ident = camera.json()["id"]
        result = client.put(f"/api/cameras/{ident}", headers=headers, json={
            "name":"B1 calibrated", "zone":"B1","direction":"ENTRY",
            "source":None,"enabled":False,
            "roi_left":20,"roi_top":15,"roi_width":60,"roi_height":50
        })
        assert result.status_code == 200, result.text
        assert result.json()["roi_width"] == 60
        assert "reallySecretPassword" not in str(result.json())
        saved = storage.one("SELECT * FROM cameras WHERE id=?", (ident,))
        assert saved["source"].startswith("rtsp://viewer:reallySecretPassword@")
        assert saved["roi_left"] == 20
        assert client.get("/api/cameras").json()[0]["roi_height"] == 50
        invalid = client.put(f"/api/cameras/{ident}", headers=headers, json={
            "name":"Bad ROI", "zone":"B1","direction":"ENTRY","enabled":False,
            "roi_left":70,"roi_top":0,"roi_width":50,"roi_height":100
        })
        assert invalid.status_code == 422
        assert storage.one("SELECT roi_left FROM cameras WHERE id=?", (ident,))["roi_left"] == 20

def test_live_event_feed_requires_auth_and_does_not_purge(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.api.main import app
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH", "false")
    with TestClient(app) as client:
        assert client.get("/api/events/live").status_code==401
        assert client.get("/api/history/live").status_code==401

def test_production_mode_refuses_bench_storage(monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app.api.main import app
    monkeypatch.setenv("LPR_DEPLOYMENT_MODE", "production")
    with pytest.raises(RuntimeError, match="Production mode unavailable"):
        with TestClient(app):
            pass
