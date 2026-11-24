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
    # First connection supplies only one observation. The second supplies two.
    # No actual camera, physical controller, or real OCR model is used.
    elapsed=[100.]
    monkeypatch.setattr(capture,"time",SimpleNamespace(monotonic=lambda:elapsed[0]))
    released=[]
    frame=np.zeros((80,120,3),dtype=np.uint8)
    class FakeCapture:
        def __init__(self,n):
            self.n=n
        def isOpened(self):return True
        def read(self):
            elapsed[0]+=3
            if self.n:
                self.n-=1
                return True,frame
            return False,None
        def release(self):released.append(True)
    streams=iter([FakeCapture(1),FakeCapture(2)])
    monkeypatch.setattr(capture,"open_camera",lambda source:next(streams))
    class Stop:
        def __init__(self):self.stopped=False
        def is_set(self):return self.stopped
        def wait(self,seconds):
            if len(released)>=2:self.stopped=True
    records=[]
    recognizer=SimpleNamespace(recognize=lambda region:[PlateMatch("ABC1234",.95)])
    worker=capture.CameraWorker({"id":1,"source":"0","zone":"B1","enabled":1},
                                recognizer,lambda *args:records.append(args))
    worker.stop_event=Stop()
    worker.run()
    assert len(records)==1
    assert records[0][0]=="ABC1234"
    assert len(released)==2
    assert worker.reconnect_count==2
    assert worker.status=="STOPPED"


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
