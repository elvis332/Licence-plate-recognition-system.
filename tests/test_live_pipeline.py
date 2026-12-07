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
