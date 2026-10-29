"""Background workers for user-configured USB and IP cameras."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable

import cv2

from .recognition import RecognitionUnavailable, Recognizer, PlateMatch


@dataclass
class CameraWorker:
    camera: dict
    recognizer: Recognizer
    on_match: Callable[[str, str, int, float], None]
    stop_event: threading.Event = field(default_factory=threading.Event)
    status: str = "CONNECTING"
    last_seen: str | None = None
    last_frame: bytes | None = None
    _thread: threading.Thread | None = None

    def start(self):
        self._thread = threading.Thread(target=self.run, daemon=True, name=f"lpr-camera-{self.camera['id']}")
        self._thread.start()

    def stop(self):
        self.stop_event.set()
        if self._thread:
            self._thread.join(timeout=2)

    def run(self):
        from datetime import datetime, timezone

        source = self.camera["source"]
        source = int(source) if str(source).isdigit() else source
        confirmed: dict[str, tuple[int, float]] = {}
        last_logged: dict[str, float] = {}
        while not self.stop_event.is_set():
            cap = cv2.VideoCapture(source)
            if not cap.isOpened():
                self.status = "OFFLINE"
                cap.release()
                self.stop_event.wait(5)
                continue
            self.status = "LIVE"
            last_analysis = 0.0
            try:
                while not self.stop_event.is_set():
                    ok, frame = cap.read()
                    if not ok:
                        self.status = "RECONNECTING"
                        break
                    self.last_seen = datetime.now(timezone.utc).isoformat(timespec="seconds")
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
                        matches = self.recognizer.recognize(frame)
                    except RecognitionUnavailable:
                        self.status = "VIDEO_ONLY"
                        continue
                    except Exception:
                        self.status = "OCR_ERROR"
                        continue
                    self.status = "LIVE"
                    for match in matches:
                        count, previous = confirmed.get(match.plate, (0, 0.0))
                        count = count + 1 if now - previous <= 12 else 1
                        confirmed[match.plate] = (count, now)
                        if count >= 2 and now - last_logged.get(match.plate, -1e10) >= 60:
                            self.on_match(match.plate, self.camera["zone"], self.camera["id"], match.confidence)
                            last_logged[match.plate] = now
                    # Avoid unbounded memory on long-running streams.
                    for plate, (_, seen) in list(confirmed.items()):
                        if now - seen > 90:
                            del confirmed[plate]
            finally:
                cap.release()
            self.stop_event.wait(3)
        self.status = "STOPPED"


class CameraManager:
    def __init__(self, recognizer: Recognizer, on_match: Callable[[str, str, int, float], None]):
        self.recognizer = recognizer
        self.on_match = on_match
        self.workers: dict[int, CameraWorker] = {}
        self._lock = threading.Lock()

    def restart(self, camera: dict | None = None, camera_id: int | None = None):
        if camera is None and camera_id is None:
            return
        ident = camera_id if camera_id is not None else camera["id"]
        with self._lock:
            old = self.workers.pop(ident, None)
            if old:
                old.stop()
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
        return {"status": worker.status, "last_seen": worker.last_seen} if worker else {"status": "DISABLED", "last_seen": None}

    def jpeg(self, camera_id: int) -> bytes | None:
        worker = self.workers.get(camera_id)
        return worker.last_frame if worker else None
