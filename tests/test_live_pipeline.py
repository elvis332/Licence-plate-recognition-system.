import threading
import time
from types import SimpleNamespace

import numpy as np

from backend.app.cameras import CameraWorker


def wait_until(predicate, timeout=3):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(.02)
    return False


class FakeCapture:
    def __init__(self):
        self.count = 0
        self.released = False

    def isOpened(self):
        return True

    def read(self):
        time.sleep(.02)
        self.count += 1
        return True, np.full((80, 160, 3), self.count % 255, dtype=np.uint8)

    def release(self):
        self.released = True


def test_capture_and_preview_continue_during_blocked_ocr(monkeypatch):
    started = threading.Event()
    unblock = threading.Event()
    calls = []
    capture = FakeCapture()

    def recognize(frame):
        calls.append(int(frame[0, 0, 0]))
        started.set()
        unblock.wait(4)
        return []

    worker = CameraWorker({"id": 1, "zone": "B1", "source": "0"},
                          SimpleNamespace(recognize=recognize), lambda *a: None)
    monkeypatch.setattr(worker, "_open", lambda source: capture)
    worker.start()
    try:
        assert started.wait(2)
        assert wait_until(lambda: worker.jpeg() is not None)
        initial = worker.info()["frames_received"]
        old_jpeg = worker.jpeg()
        assert wait_until(lambda: worker.info()["frames_received"] >= initial + 20)
        assert wait_until(lambda: worker.jpeg() is not None and worker.jpeg() != old_jpeg)
        assert worker.info()["frame_age_seconds"] < 1
        assert len(calls) == 1
        unblock.set()
        assert wait_until(lambda: len(calls) >= 2)
        assert worker.info()["ocr_frames_skipped"] > 0
    finally:
        unblock.set()
        assert worker.stop()
    assert capture.released


def test_stale_or_invalidated_preview_is_not_returned():
    worker = CameraWorker({"id": 1}, None, lambda *a: None)
    worker.status = "LIVE"
    worker.last_frame = b"test"
    worker.last_frame_monotonic = time.monotonic() - 10
    worker._preview_at = time.monotonic() - 10
    assert worker.info()["status"] == "STALE"
    assert worker.jpeg() is None
    worker._invalidate("RECONNECTING", "READ_FAILED")
    assert worker.jpeg() is None
    assert worker.info()["reconnect_count"] == 1

def test_visitor_approval_rearms_two_fresh_votes_without_sixty_second_wait(monkeypatch):
    from backend.app import cameras as module
    from backend.app.recognition import PlateMatch
    monkeypatch.delenv("LPR_CAPTURE_ONLY",raising=False)
    clock=[100.]
    token=[None]
    calls=[0]
    recorded=[]
    monkeypatch.setattr(module,"time",SimpleNamespace(monotonic=lambda:clock[0]))
    frame=np.zeros((80,120,3),dtype=np.uint8)
    class Stop:
        def is_set(self):return calls[0]>=5
        def wait(self,seconds):
            calls[0]+=1
            clock[0]+=1
            if calls[0]==2: token[0]=7
            worker.last_frame_monotonic=clock[0]
            worker._latest=(calls[0]+1,0,clock[0],frame)
    def write(*args):
        recorded.append((calls[0],token[0]))
        return {"visitor_permit_id":token[0]}
    worker=module.CameraWorker({"id":1,"zone":"FRONT","source":"0"},
        SimpleNamespace(recognize=lambda f:[PlateMatch("ABC1234",.95)]),write,permit_token=lambda p:token[0])
    worker.stop_event=Stop()
    worker.last_frame_monotonic=clock[0]
    worker._latest=(1,0,clock[0],frame)
    worker._analyze()
    assert recorded==[(1,None),(3,7)]
