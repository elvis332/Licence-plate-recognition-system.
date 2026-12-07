import os
import time
import numpy as np
import pytest

from backend.app.recognition import PlateMatch, RecognitionError
from backend.app.recognition_process import ProcessRecognizer


class FakeEngine:
    last_inference_at = "2026-12-07T00:00:00+00:00"
    def recognize(self, frame):
        assert int(frame[0,0,0]) == 77
        return [PlateMatch("ABC1234", .95)]
    def recognize_live(self, frame):
        return self.recognize(frame)


class SlowEngine(FakeEngine):
    def recognize(self, frame):
        time.sleep(10)
        return []


def test_spawned_worker_shared_memory_and_clean_restart():
    engine = ProcessRecognizer(factory=FakeEngine, timeout=8)
    frame = np.full((80,160,3),77,dtype=np.uint8)
    try:
        assert engine.recognize_live(frame)==[PlateMatch("ABC1234",.95)]
        pid=engine.process_pid
        assert pid and pid != os.getpid()
        assert engine.recognize(frame)==[PlateMatch("ABC1234",.95)]
        assert engine.process_pid==pid
        engine.close()
        assert engine.process_pid is None
        engine.reset()
        assert engine.recognize_live(frame)==[PlateMatch("ABC1234",.95)]
    finally:
        engine.close()
    assert engine.process_pid is None


def test_subprocess_timeout_discards_worker():
    engine=ProcessRecognizer(factory=SlowEngine,timeout=1.0)
    try:
        with pytest.raises(RecognitionError,match="OCR_PROCESS_TIMEOUT"):
            engine.recognize(np.zeros((80,160,3),dtype=np.uint8))
        assert engine.process_pid is None
    finally:
        engine.close()
