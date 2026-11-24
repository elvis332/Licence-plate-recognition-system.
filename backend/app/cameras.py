"""Background workers for user-configured USB and IP cameras."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import cv2

from .recognition import RecognitionUnavailable, Recognizer
from .tracking import ObservationTracker


def crop_recognition_region(frame, camera: dict):
    """Hardware-independent plate search ROI; coordinates stored as percentages.

    Preview remains the full image; only the OCR region is restricted.
    """
    h, w = frame.shape[:2]
    if w <= 0 or h <= 0:
        raise ValueError("Empty camera frame")
    left = max(0, min(90, int(camera.get("roi_left", 0))))
    top = max(0, min(90, int(camera.get("roi_top", 0))))
    width = max(10, min(100, int(camera.get("roi_width", 100))))
    height = max(10, min(100, int(camera.get("roi_height", 100))))
    x1, y1 = round(w * left / 100), round(h * top / 100)
    x2, y2 = round(w * min(100, left + width) / 100), round(h * min(100, top + height) / 100)
    if x2 <= x1 or y2 <= y1:
        raise ValueError("Invalid recognition region")
    return frame[y1:y2, x1:x2]


@dataclass
class CameraWorker:
    camera: dict
    recognizer: Recognizer
    on_match: Callable[[str, str, str, int, float], None]
    stop_event: threading.Event = field(default_factory=threading.Event)
    status: str = "CONNECTING"
    last_seen: str | None = None
    last_frame: bytes | None = None
    last_frame_monotonic: float | None = None
    frame_width: int | None = None
    frame_height: int | None = None
    frames_received: int = 0
    reconnect_count: int = 0
    last_error_code: str | None = None
    _thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self.run, daemon=True, name=f"lpr-camera-{self.camera['id']}")
        self._thread.start()

    def stop(self) -> bool:
        self.stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        # A stalled capture may outlive the timeout; never start another
        # worker for the same camera until the old thread exits.
        return not (self._thread and self._thread.is_alive())

    def run(self):
        from datetime import datetime, timezone

        source = self.camera["source"]
        source = int(source) if str(source).isdigit() else source
        tracker = ObservationTracker()
        while not self.stop_event.is_set():
            tracker.reset()
            self.status = "CONNECTING"
            self.last_frame = None
            self.last_frame_monotonic = None
            try:
                if isinstance(source, str):
                    cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG, [
                        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                        cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000,
                    ])
                else:
                    cap = cv2.VideoCapture(source)
            except Exception:
                self.status = "OFFLINE"
                self.last_error_code = "OPEN_FAILED"
                self.reconnect_count += 1
                self.stop_event.wait(5)
                continue
            if not cap.isOpened():
                self.status = "OFFLINE"
                self.last_error_code = "OPEN_FAILED"
                self.reconnect_count += 1
                cap.release()
                self.stop_event.wait(5)
                continue
            self.status = "CONNECTING"
            last_analysis = 0.0
            try:
                while not self.stop_event.is_set():
                    ok, frame = cap.read()
                    if not ok or frame is None:
                        self.status = "RECONNECTING"
                        self.last_error_code = "READ_FAILED"
                        self.reconnect_count += 1
                        break
                    self.last_seen = datetime.now(timezone.utc).isoformat(timespec="seconds")
                    self.last_frame_monotonic = time.monotonic()
                    self.frame_height, self.frame_width = frame.shape[:2]
                    self.frames_received += 1
                    # In-memory preview only. Images are not stored on disk.
                    reduced = frame
                    if frame.shape[1] > 960:
                        ratio = 960 / frame.shape[1]
                        reduced = cv2.resize(frame, (960, int(frame.shape[0] * ratio)))
                    encoded, jpg = cv2.imencode(".jpg", reduced, [cv2.IMWRITE_JPEG_QUALITY, 72])
                    if encoded:
                        self.last_frame = jpg.tobytes()
                    now = time.monotonic()
                    if now - last_analysis < 2.0:
                        continue
                    last_analysis = now
                    try:
                        region = crop_recognition_region(frame, self.camera)
                        matches = self.recognizer.recognize(region)
                    except RecognitionUnavailable:
                        tracker.reset()
                        self.status = "VIDEO_ONLY"
                        self.last_error_code = "OCR_UNAVAILABLE"
                        continue
                    except Exception:
                        tracker.reset()
                        self.status = "OCR_ERROR"
                        self.last_error_code = "OCR_INFERENCE_FAILED"
                        continue
                    self.status = "LIVE"
                    self.last_error_code = None
                    if self.stop_event.is_set():
                        break
                    for match in tracker.observe(matches, time.monotonic()):
                        if self.stop_event.is_set():
                            break
                        try:
                            self.on_match(match.plate, self.camera["zone"], self.camera.get("direction", "UNSPECIFIED"), self.camera["id"], match.confidence)
                        except Exception:
                            self.status = "EVENT_ERROR"
                            self.last_error_code = "EVENT_WRITE_FAILED"
                            continue
                        tracker.mark_logged(match.plate, time.monotonic())
            except Exception:
                self.status = "RECONNECTING"
                self.last_error_code = "CAPTURE_FAILED"
                self.reconnect_count += 1
            finally:
                cap.release()
            self.stop_event.wait(3)
        self.status = "STOPPED"


class CameraManager:
    def __init__(self, recognizer: Recognizer, on_match: Callable[[str, str, str, int, float], None]):
        self.recognizer = recognizer
        self.on_match = on_match
        self.workers: dict[int, CameraWorker] = {}
        self._lock = threading.Lock()

    def restart(self, camera: dict | None = None, camera_id: int | None = None):
        if camera is None and camera_id is None:
            return
        ident = camera_id if camera_id is not None else camera["id"]
        with self._lock:
            old = self.workers.get(ident)
            if old:
                if not old.stop():
                    raise RuntimeError(
                        "Camera capture is still stopping; retry after the worker exits"
                    )
                self.workers.pop(ident, None)
            if camera and camera["enabled"]:
                worker = CameraWorker(camera, self.recognizer, self.on_match)
                self.workers[ident] = worker
                worker.start()

    def shutdown(self):
        with self._lock:
            for worker in self.workers.values():
                worker.stop()
            self.workers.clear()

    def info(self, camera_id: int) -> dict:
        worker = self.workers.get(camera_id)
        if not worker:
            return {"status": "DISABLED", "last_seen": None,
                    "frame_age_seconds": None, "frame_width": None,
                    "frame_height": None, "frames_received": 0,
                    "reconnect_count": 0, "last_error_code": None}
        age = (time.monotonic() - worker.last_frame_monotonic
               if worker.last_frame_monotonic is not None else None)
        status = worker.status
        if worker.stop_event.is_set():
            status = "STOPPING" if worker._thread and worker._thread.is_alive() else "STOPPED"
        elif worker._thread and not worker._thread.is_alive():
            status = "OFFLINE"
        if status in ("LIVE", "VIDEO_ONLY", "OCR_ERROR", "EVENT_ERROR") and (age is None or age > 15):
            status = "STALE"
        return {
            "status": status, "last_seen": worker.last_seen,
            "frame_age_seconds": round(age, 1) if age is not None else None,
            "frame_width": worker.frame_width, "frame_height": worker.frame_height,
            "frames_received": worker.frames_received,
            "reconnect_count": worker.reconnect_count,
            "last_error_code": worker.last_error_code,
        }

    def jpeg(self, camera_id: int) -> bytes | None:
        worker = self.workers.get(camera_id)
        if not worker or self.info(camera_id)["status"] not in ("LIVE", "VIDEO_ONLY", "OCR_ERROR", "EVENT_ERROR"):
            return None
        return worker.last_frame
