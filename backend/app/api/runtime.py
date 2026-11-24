"""Shared observation-only runtime; one process per LPR instance."""
from .. import storage
from ..cameras import CameraManager
from ..recognition import Recognizer

recognizer = Recognizer()


def record_plate(plate: str, zone: str, direction: str, camera_id: int, confidence: float) -> None:
    storage.log_event(plate, zone, confidence, camera_id, "CAMERA", direction)


cameras = CameraManager(recognizer, record_plate)


