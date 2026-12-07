from pathlib import Path
from types import SimpleNamespace
import sqlite3

import numpy as np

from backend.app import storage
from backend.app import cameras as capture
from backend.app.diagnostics import camera_diagnostics
from backend.app.recognition import PlateMatch
from scripts.backup_database import backup
from scripts.verify_backup import verify_backup


def test_camera_health_distinguishes_video_recognition_and_missing_workers():
    configured = [
        {"id":i, "name":f"Camera {i}", "zone":"B1", "enabled":i!=5}
        for i in range(1,7)
    ]
    states = {
        1: {"status":"LIVE","frame_age_seconds":1,"analysis_age_seconds":2},
        2: {"status":"LIVE","frame_age_seconds":1,"analysis_age_seconds":45},
        3: {"status":"DISABLED"},
        4: {"status":"OCR_ERROR","frame_age_seconds":2,"last_error_code":"OCR_INFERENCE_FAILED"},
        5: {"status":"OFFLINE"},
        6: {"status":"CONNECTING","worker_age_seconds":2},
    }
    report = camera_diagnostics(configured,lambda ident:states[ident])
    assert report["enabled"]==5
    assert report["disabled"]==1
    assert report["video_healthy"]==3
    assert report["recognition_healthy"]==1
    assert {a["code"] for a in report["alerts"]}=={"OCR_STALE","WORKER_MISSING","OCR_INFERENCE_FAILED"}


def test_capture_reconnect_resets_confirmation(monkeypatch):
    clock=[100.]
    monkeypatch.setattr(capture,"time",SimpleNamespace(monotonic=lambda:clock[0]))
    frame=np.zeros((80,120,3),dtype=np.uint8)
    records=[]
    calls=[0]
    class Stop:
        def is_set(self):return calls[0]>=3
        def wait(self,seconds):
            calls[0]+=1
            clock[0]+=1
            if calls[0]==1:
                worker._invalidate("RECONNECTING","READ_FAILED")
                worker.status="LIVE"
            worker.last_frame_monotonic=clock[0]
            worker._latest=(calls[0]+1,worker._generation,clock[0],frame)
    worker=capture.CameraWorker({"id":1,"source":"0","zone":"B1","enabled":1},
        SimpleNamespace(recognize=lambda f:[PlateMatch("ABC1234",.95)]),
        lambda *args:records.append((calls[0],args)))
    worker.stop_event=Stop()
    worker._latest=(1,0,clock[0],frame)
    worker.last_frame_monotonic=clock[0]
    worker._analyze()
    assert len(records)==1 and records[0][0]==2
    assert worker.reconnect_count==1


def test_isolated_backup_recovery_does_not_change_source(tmp_path,monkeypatch):
    db=tmp_path/"live.sqlite3"
    monkeypatch.setattr(storage,"DB_PATH",db)
    storage.init_db()
    storage.execute("INSERT INTO vehicles(plate,owner,zones,created_at) VALUES(?,?,?,?)",
                    ("ABC1234","test","BOTH",storage.utcnow()))
    saved=backup(db,tmp_path/"backup.sqlite3")
    before=saved.read_bytes()
    report=verify_backup(saved)
    assert report["ok"] and report["counts"]["vehicles"]==1
    assert saved.read_bytes()==before
    assert storage.one("SELECT COUNT(*) AS n FROM vehicles")["n"]==1
    assert "ABC1234" not in str(report)
