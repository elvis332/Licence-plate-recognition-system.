"""Shared observation-only runtime; one process per LPR instance."""
import os
from .. import storage
from ..cameras import CameraManager
from ..recognition import Recognizer

from ..recognition_process import ProcessRecognizer

_mode = os.getenv("LPR_RECOGNITION_MODE", "thread").strip().lower()
if _mode not in ("thread", "process", "service"):
    raise RuntimeError("Invalid LPR_RECOGNITION_MODE")
from ..recognition_link import RemoteRecognizer, RemoteCameras
recognizer = RemoteRecognizer() if _mode == "service" else ProcessRecognizer() if _mode == "process" else Recognizer()


def record_plate(plate: str, zone: str, direction: str, camera_id: int, confidence: float, evidence_jpeg: bytes | None = None) -> None:
    return storage.log_event(plate, zone, confidence, camera_id, "CAMERA", direction, evidence_jpeg=evidence_jpeg)


cameras = RemoteCameras() if _mode == "service" else CameraManager(recognizer, record_plate, storage.visitor_permit_token)


