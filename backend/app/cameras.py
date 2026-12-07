"""Independent camera acquisition, JPEG preview and OCR with one latest-frame slot."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import cv2

from .recognition import RecognitionUnavailable, Recognizer

PREVIEW_INTERVAL = .2
ANALYSIS_INTERVAL = .10  # Latest distinct frame; actual throughput limited by OCR.
RECEIVE_STALE = 3.0
RESULT_MAX_AGE = 15.0  # Observation-only; never a gate authorization deadline.


@dataclass
class CameraWorker:
    camera: dict
    recognizer: Recognizer
    on_match: Callable[[str, str, str, int, float], None]
    stop_event: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)
    _threads: list = field(default_factory=list)
    _latest: tuple | None = None
    _generation: int = 0
    status: str = "CONNECTING"
    last_seen: str | None = None
    last_frame: bytes | None = None
    last_frame_monotonic: float | None = None
    frame_width: int | None = None
    frame_height: int | None = None
    frames_received: int = 0
    reconnect_count: int = 0
    last_error_code: str | None = None
    _preview_at: float | None = None
    _fps: float | None = None
    _ocr_ms: float | None = None
    _ocr_error: str | None = None
    _ocr_skipped: int = 0
    _ocr_outcome: str = "NOT_TESTED"
    _ocr_matches: list = field(default_factory=list)
    _ocr_expired: int = 0
    _record_ms: float | None = None
    _db_write_ms: float | None = None

    def start(self):
        if self._threads:
            raise RuntimeError("Camera already started")
        for name, target in (("capture", self.run), ("preview", self._preview), ("ocr", self._analyze)):
            thread = threading.Thread(target=target, daemon=True,
                                      name=f"lpr-{name}-{self.camera['id']}")
            self._threads.append(thread)
            thread.start()

    def stop(self) -> bool:
        self.stop_event.set()
        deadline = time.monotonic() + 2
        for thread in self._threads:
            if thread.is_alive():
                thread.join(max(0, deadline - time.monotonic()))
        return not any(t.is_alive() for t in self._threads)

    def _invalidate(self, status, error=None):
        with self._lock:
            self._generation += 1
            self._latest = None
            self.last_frame = None
            self.last_frame_monotonic = None
            self._preview_at = None
            self._fps = None
            self._ocr_ms = None
            self._ocr_error = None
            self._ocr_outcome = "STREAM_RESET"
            self._ocr_matches = []
            self.status = status
            self.last_error_code = error
            if error:
                self.reconnect_count += 1

    def _open(self, source):
        if isinstance(source, str) and source.lower().startswith(("rtsp://", "http://", "https://")):
            return cv2.VideoCapture(source, cv2.CAP_FFMPEG, [
                cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 5000,
                cv2.CAP_PROP_READ_TIMEOUT_MSEC, 3000,
            ])
        return cv2.VideoCapture(source)

    def run(self):
        source = self.camera["source"]
        source = int(source) if str(source).isdigit() else source
        while not self.stop_event.is_set():
            cap = None
            delay = 3
            try:
                cap = self._open(source)
                if not cap.isOpened():
                    self._invalidate("OFFLINE", "OPEN_FAILED")
                    delay = 5
                else:
                    self._invalidate("CONNECTING")
                    started = time.monotonic()
                    count = 0
                    while not self.stop_event.is_set():
                        ok, frame = cap.read()
                        if self.stop_event.is_set():
                            break
                        if not ok or frame is None or not frame.size:
                            self._invalidate("RECONNECTING", "READ_FAILED")
                            break
                        now = time.monotonic()
                        count += 1
                        with self._lock:
                            self.frames_received += 1
                            # Consumers read immutable-by-convention arrays; never queue them.
                            self._latest = (self.frames_received, self._generation, now, frame)
                            self.last_frame_monotonic = now
                            self.last_seen = datetime.now(timezone.utc).isoformat(timespec="seconds")
                            self.frame_height, self.frame_width = frame.shape[:2]
                            self.status = "LIVE"
                            self.last_error_code = None
                            if now - started >= 1:
                                self._fps = round(count / (now - started), 2)
                                started, count = now, 0
            except Exception:
                self._invalidate("RECONNECTING", "CAPTURE_FAILED")
            finally:
                if cap is not None:
                    cap.release()
            self.stop_event.wait(delay)
        self._invalidate("STOPPED")

    def _sample(self):
        with self._lock:
            return self._latest

    def _preview(self):
        last_seq = -1
        while not self.stop_event.is_set():
            sample = self._sample()
            if sample is not None:
                seq, generation, received, frame = sample
                if seq != last_seq and time.monotonic() - received <= RECEIVE_STALE:
                    last_seq = seq
                    try:
                        reduced = frame
                        if frame.shape[1] > 960:
                            reduced = cv2.resize(frame, (960, max(1, int(frame.shape[0] * 960 / frame.shape[1]))))
                        ok, jpg = cv2.imencode(".jpg", reduced, [cv2.IMWRITE_JPEG_QUALITY, 72])
                        if ok:
                            with self._lock:
                                if generation == self._generation and not self.stop_event.is_set():
                                    self.last_frame = jpg.tobytes()
                                    self._preview_at = received
                    except Exception:
                        with self._lock:
                            if generation == self._generation:
                                self.last_frame = None
                                self._preview_at = None
            self.stop_event.wait(PREVIEW_INTERVAL)

    def _analyze(self):
        last_seq, last_generation = -1, -1
        confirmed, logged = {}, {}
        while not self.stop_event.is_set():
            sample = self._sample()
            if sample is None or sample[0] == last_seq or time.monotonic() - sample[2] > RECEIVE_STALE:
                self.stop_event.wait(.05)
                continue
            seq, generation, received, frame = sample
            if generation != last_generation:
                confirmed.clear()
                last_generation = generation
            with self._lock:
                if generation != self._generation:
                    continue
                if last_seq >= 0:
                    self._ocr_skipped += max(0, seq - last_seq - 1)
            last_seq = seq
            start = time.monotonic()
            error = None
            try:
                recognize = getattr(self.recognizer, "recognize_live", self.recognizer.recognize)
                matches = recognize(frame)
            except RecognitionUnavailable:
                matches, error = [], "OCR_UNAVAILABLE"
            except Exception:
                matches, error = [], "OCR_INFERENCE_FAILED"
            end = time.monotonic()
            with self._lock:
                valid = generation == self._generation and not self.stop_event.is_set()
                if valid:
                    self._ocr_ms = round((end - start) * 1000, 1)
                    self._ocr_error = error
                    self._ocr_matches = [{"plate": m.plate, "confidence": round(float(m.confidence), 3)}
                                         for m in matches[:5]]
                    if error:
                        self._ocr_outcome = error
                    elif end - received > RESULT_MAX_AGE:
                        self._ocr_expired += 1
                        self._ocr_outcome = "RESULT_EXPIRED"
                        valid = False
                    elif self.last_frame_monotonic is None or end - self.last_frame_monotonic > RECEIVE_STALE:
                        self._ocr_outcome = "STREAM_STALE"
                        valid = False
                    else:
                        self._ocr_outcome = "WAITING_CONFIRMATION" if matches else "NO_PLATE"
            if valid and not error:
                outcome = "WAITING_CONFIRMATION" if matches else "NO_PLATE"
                for match in matches:
                    if self.stop_event.is_set() or generation != self._generation:
                        break
                    count, previous, first = confirmed.get(match.plate, (0, 0.0, received))
                    if count and received - previous <= 12:
                        count += 1
                    else:
                        count, first = 1, received
                    confirmed[match.plate] = (count, received, first)
                    if count >= 2 and end - logged.get(match.plate, -1e10) >= 60:
                        try:
                            write_start = time.monotonic()
                            self.on_match(match.plate, self.camera["zone"],
                                          self.camera.get("direction", "UNSPECIFIED"),
                                          self.camera["id"], match.confidence)
                            committed = time.monotonic()
                            logged[match.plate] = committed
                            # Local receive-to-commit includes both observations, not camera transport.
                            with self._lock:
                                if generation == self._generation:
                                    self._record_ms = round((committed - first) * 1000, 1)
                                    self._db_write_ms = round((committed - write_start) * 1000, 1)
                            outcome = "RECORDED"
                        except Exception:
                            with self._lock:
                                if generation == self._generation:
                                    self._ocr_error = "EVENT_WRITE_FAILED"
                                    outcome = "EVENT_WRITE_FAILED"
                    elif count >= 2 and outcome not in ("RECORDED", "EVENT_WRITE_FAILED"):
                        outcome = "DUPLICATE_COOLDOWN"
                with self._lock:
                    if generation == self._generation and not self.stop_event.is_set():
                        self._ocr_outcome = outcome
                confirmed = {p: v for p, v in confirmed.items() if end - v[1] <= 90}
                logged = {p: v for p, v in logged.items() if end - v <= 60}
            else:
                confirmed.clear()
            self.stop_event.wait(max(0, ANALYSIS_INTERVAL - (time.monotonic() - start)))

    def _info_locked(self):
        now = time.monotonic()
        age = now - self.last_frame_monotonic if self.last_frame_monotonic is not None else None
        preview_age = now - self._preview_at if self._preview_at is not None else None
        status = self.status
        if status == "LIVE":
            if age is None or age > RECEIVE_STALE:
                status = "STALE"
            elif self._ocr_error == "OCR_UNAVAILABLE":
                status = "VIDEO_ONLY"
            elif self._ocr_error:
                status = "OCR_ERROR"
        return dict(status=status, last_seen=self.last_seen,
                    frame_age_seconds=round(age, 2) if age is not None else None,
                    preview_age_seconds=round(preview_age, 2) if preview_age is not None else None,
                    frame_width=self.frame_width, frame_height=self.frame_height,
                    frames_received=self.frames_received, reconnect_count=self.reconnect_count,
                    last_error_code=self.last_error_code or self._ocr_error,
                    capture_fps=self._fps, ocr_inference_ms=self._ocr_ms,
                    ocr_frames_skipped=self._ocr_skipped, ocr_outcome=self._ocr_outcome,
                    ocr_matches=list(self._ocr_matches), ocr_expired_results=self._ocr_expired,
                    last_record_ms=self._record_ms, last_db_write_ms=self._db_write_ms)

    def info(self):
        with self._lock:
            return self._info_locked()

    def jpeg(self):
        with self._lock:
            info = self._info_locked()
            age = info["preview_age_seconds"]
            if info["status"] not in ("LIVE", "VIDEO_ONLY", "OCR_ERROR") or age is None or age > RECEIVE_STALE:
                return None
            return self.last_frame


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
                    "reconnect_count": 0, "last_error_code": None,
                    "capture_fps": None, "ocr_inference_ms": None,
                    "preview_age_seconds": None, "ocr_frames_skipped": 0,
                    "ocr_outcome": "NOT_TESTED", "ocr_matches": [], "ocr_expired_results": 0,
                    "last_record_ms": None, "last_db_write_ms": None}
        return worker.info()

    def jpeg(self, camera_id: int) -> bytes | None:
        worker = self.workers.get(camera_id)
        return worker.jpeg() if worker else None
