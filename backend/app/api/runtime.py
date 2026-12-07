"""Shared observation-only runtime; one process per LPR instance."""
import os
from .. import storage
from ..cameras import CameraManager
from ..recognition import Recognizer

from ..recognition_process import ProcessRecognizer

_mode = os.getenv("LPR_RECOGNITION_MODE", "thread").strip().lower()
if _mode not in ("thread", "process"):
    raise RuntimeError("Invalid LPR_RECOGNITION_MODE")
recognizer = ProcessRecognizer() if _mode == "process" else Recognizer()


def record_plate(plate: str, zone: str, direction: str, camera_id: int, confidence: float, evidence_jpeg: bytes | None = None) -> None:
    storage.log_event(plate, zone, confidence, camera_id, "CAMERA", direction, evidence_jpeg=evidence_jpeg)


cameras = CameraManager(recognizer, record_plate)


