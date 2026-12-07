import pytest
import numpy as np
from types import SimpleNamespace

from backend.app import cameras
from backend.app.recognition import PlateMatch, Recognizer, RecognitionError


@pytest.mark.parametrize("elapsed,expected,outcome", [
    (5.7, 1, "RECORDED"),
    (16.0, 0, "RESULT_EXPIRED"),
])
def test_live_observation_deadline(monkeypatch, elapsed, expected, outcome):
    # Deterministic clock: two consecutive distinct frames and ongoing fresh acquisition.
    clock = [100.0]
    monkeypatch.setattr(cameras, "time", SimpleNamespace(monotonic=lambda: clock[0]))
    calls = []
    frame = np.zeros((80, 160, 3), dtype=np.uint8)
    iterations = [0]
    class Stop:
        def is_set(self):
            return iterations[0] >= 2
        def wait(self, _):
            iterations[0] += 1
    def recognize(_frame):
        clock[0] += elapsed
        worker.last_frame_monotonic = clock[0]
        worker._latest = (iterations[0] + 2, 0, clock[0], frame)
        return [PlateMatch("ABC1234", .95)]
    worker = cameras.CameraWorker({"id": 1, "zone": "B1"}, SimpleNamespace(recognize=recognize),
                                  lambda *args: calls.append(args))
    worker.stop_event = Stop()
    worker.last_frame_monotonic = clock[0]
    worker._latest = (1, 0, clock[0], frame)
    worker.status = "LIVE"
    worker._analyze()
    assert len(calls) == expected
    info = worker.info()
    assert info["ocr_outcome"] == outcome
    assert info["ocr_matches"] == [{"plate": "ABC1234", "confidence": .95}]
    assert info["ocr_expired_results"] == (2 if expected == 0 else 0)


def test_live_roi_keeps_original_pixels_and_limits_proposals(monkeypatch):
    recognizer = Recognizer()
    image = np.zeros((100, 200, 3), dtype=np.uint8)
    image[25:75, 50:150] = 77
    monkeypatch.setenv("LPR_LIVE_ROI", ".25,.25,.75,.75")
    def fake_recognize(frame, **kwargs):
        assert frame.shape == (50, 100, 3)
        assert np.all(frame == 77)
        assert kwargs == {"max_candidates": 3, "proposal_width": 1600}
        return []
    monkeypatch.setattr(recognizer, "recognize", fake_recognize)
    assert recognizer.recognize_live(image) == []
    monkeypatch.setenv("LPR_LIVE_ROI", "0,0,2,1")
    with pytest.raises(RecognitionError, match="INVALID_LIVE_ROI"):
        recognizer.recognize_live(image)
