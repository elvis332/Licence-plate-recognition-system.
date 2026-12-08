"""Independent camera acquisition, JPEG preview and OCR with one latest-frame slot."""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable

import cv2

from .recognition import RecognitionUnavailable, Recognizer
from .devices.camera_source import open_camera
from .tracking import ObservationTracker
from .stream_clock import StreamClock


PREVIEW_INTERVAL = .2
ANALYSIS_INTERVAL = .10  # Latest distinct frame; actual throughput limited by OCR.
RECEIVE_STALE = 3.0
RESULT_MAX_AGE = 15.0  # Observation-only; never a gate authorization deadline.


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
    on_match: Callable[[str, str, str, int, float, bytes | None], None]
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
    _source_lag: float | None = None
    _source_clock: str = 'UNVERIFIED'
    _backlog_resets: int = 0
    _ocr_ms: float | None = None
    _ocr_error: str | None = None
    _ocr_skipped: int = 0
    _ocr_outcome: str = "NOT_TESTED"
    _ocr_matches: list = field(default_factory=list)
    _ocr_expired: int = 0
    _record_ms: float | None = None
    _db_write_ms: float | None = None
    last_analysis_monotonic: float | None = None
    started_monotonic: float = field(default_factory=lambda: time.monotonic())
    permit_token: Callable | None = None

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
            self._source_lag = None
            self._source_clock = 'UNVERIFIED'
            if error in ('SOURCE_BACKLOG','SOURCE_TIMESTAMP_RESET'):
                self._backlog_resets += 1
            self._ocr_ms = None
            self._ocr_error = None
            self._ocr_outcome = "STREAM_RESET"
            self._ocr_matches = []
            self.last_analysis_monotonic = None
            self.status = status
            self.last_error_code = error
            if error:
                self.reconnect_count += 1

    def _open(self, source):
        return open_camera(source)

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
                    clock = StreamClock()
                    pts_prop = getattr(cv2, "CAP_PROP_PTS", None)
                    fps = 0.
                    if isinstance(source,str) and pts_prop is not None and hasattr(cap,"get"):
                        try:
                            fps = float(cap.get(cv2.CAP_PROP_FPS))
                        except Exception:
                            fps = 0.
                    while not self.stop_event.is_set():
                        ok, frame = cap.read()
                        if self.stop_event.is_set():
                            break
                        if not ok or frame is None or not frame.size:
                            self._invalidate("RECONNECTING", "READ_FAILED")
                            break
                        now = time.monotonic()
                        reset = False
                        if fps > 0:
                            try:
                                reset = clock.update(now,float(cap.get(pts_prop)),fps)
                            except (TypeError,ValueError,cv2.error):
                                clock.state,clock.lag="UNVERIFIED",None
                        if reset:
                            self._invalidate("RECONNECTING","SOURCE_TIMESTAMP_RESET" if clock.state=="DISCONTINUITY" else "SOURCE_BACKLOG")
                            delay=1
                            break
                        if clock.state=="BACKLOG":
                            # Do not publish a frame known to be falling behind.
                            with self._lock:
                                if self.status!="STALE":
                                    self._generation+=1
                                self._latest=None
                                self.last_frame=None
                                self._preview_at=None
                                self.last_frame_monotonic=None
                                self.status="STALE"
                                self.last_error_code="SOURCE_BACKLOG"
                                self._source_lag=clock.lag
                                self._source_clock=clock.state
                            continue
                        count += 1
                        with self._lock:
                            self.frames_received += 1
                            # Consumers read immutable-by-convention arrays; never queue them.
                            self._latest = (self.frames_received, self._generation, now, frame)
                            self.last_frame_monotonic = now
                            self.last_seen = datetime.now(timezone.utc).isoformat(timespec="seconds")
                            self.frame_height, self.frame_width = frame.shape[:2]
                            self._source_lag=clock.lag if clock.state=="RELATIVE_OK" else None
                            self._source_clock=clock.state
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
        tracker = ObservationTracker()
        first_seen = {}
        logged_permits = {}
        if os.getenv('LPR_CAPTURE_ONLY','false').strip().lower() in ('1','true','yes'):
            with self._lock:
                self._ocr_outcome = 'CAPTURE_ONLY'
                self._ocr_error = 'OCR_UNAVAILABLE'
            while not self.stop_event.wait(.25):
                with self._lock:
                    self._ocr_outcome = 'CAPTURE_ONLY'
                    self._ocr_error = 'OCR_UNAVAILABLE'
            return
        while not self.stop_event.is_set():
            sample = self._sample()
            if sample is None or sample[0] == last_seq or time.monotonic() - sample[2] > RECEIVE_STALE:
                self.stop_event.wait(.05)
                continue
            seq, generation, received, frame = sample
            if generation != last_generation:
                tracker.reset()
                first_seen.clear()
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
                matches = recognize(crop_recognition_region(frame, self.camera))
            except RecognitionUnavailable:
                matches, error = [], "OCR_UNAVAILABLE"
            except Exception:
                matches, error = [], "OCR_INFERENCE_FAILED"
            end = time.monotonic()
            with self._lock:
                valid = generation == self._generation and not self.stop_event.is_set()
                if valid:
                    self._ocr_ms = round((end - start) * 1000, 1)
                    if not error:
                        self.last_analysis_monotonic = end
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
                # An approved or revoked visit must be re-evaluated from new
                # frames, rather than waiting for the old denied-event cooldown.
                if self.permit_token:
                    logged_permits={plate:token for plate,token in logged_permits.items() if plate in tracker.logged}
                    for match in matches:
                        if match.plate not in tracker.logged or match.plate not in logged_permits:
                            continue
                        try:
                            changed=self.permit_token(match.plate)!=logged_permits[match.plate]
                        except Exception:
                            # No fresh authorization from a failed lookup.
                            tracker.reset()
                            first_seen.clear()
                            with self._lock:
                                self._ocr_error="EVENT_WRITE_FAILED"
                            matches=[]
                            break
                        if changed:
                            tracker.logged.pop(match.plate,None)
                            tracker.previous.pop(match.plate,None)
                            first_seen.pop(match.plate,None)
                            logged_permits.pop(match.plate,None)
                prior = dict(tracker.previous)
                confirmed = tracker.observe(matches, received)
                first_seen = {plate: first_seen.get(plate, received) if plate in prior and received-prior[plate][1]<=tracker.max_gap else received
                              for plate in tracker.previous}
                outcome = "WAITING_CONFIRMATION" if tracker.previous else ("LOW_CONFIDENCE" if matches else "NO_PLATE")
                if tracker.previous and not confirmed and any(
                    count >= tracker.required_frames and received - tracker.logged.get(plate, -1e10) < tracker.cooldown
                    for plate, (count, _, _) in tracker.previous.items()
                ):
                    outcome = "DUPLICATE_COOLDOWN"
                for match in confirmed:
                    if self.stop_event.is_set() or generation != self._generation:
                        break
                    try:
                        write_start = time.monotonic()
                        recorded=self.on_match(match.plate, self.camera["zone"],
                                      self.camera.get("direction", "UNSPECIFIED"),
                                      self.camera["id"], match.confidence, match.evidence_jpeg)
                        committed = time.monotonic()
                        tracker.mark_logged(match.plate, committed)
                        if isinstance(recorded,dict):
                            logged_permits[match.plate]=recorded.get('visitor_permit_id')
                        with self._lock:
                            if generation == self._generation:
                                self._record_ms = round((committed - first_seen[match.plate]) * 1000, 1)
                                self._db_write_ms = round((committed - write_start) * 1000, 1)
                        outcome = "RECORDED"
                    except Exception:
                        with self._lock:
                            if generation == self._generation:
                                self._ocr_error = "EVENT_WRITE_FAILED"
                        outcome = "EVENT_WRITE_FAILED"
                with self._lock:
                    if generation == self._generation and not self.stop_event.is_set():
                        self._ocr_outcome = outcome
            else:
                tracker.reset()
                first_seen.clear()
            self.stop_event.wait(max(0, ANALYSIS_INTERVAL - (time.monotonic() - start)))

    def _info_locked(self):
        now = time.monotonic()
        age = now - self.last_frame_monotonic if self.last_frame_monotonic is not None else None
        preview_age = now - self._preview_at if self._preview_at is not None else None
        status = self.status
        if self._threads and self.stop_event.is_set():
            status = "STOPPING" if any(t.is_alive() for t in self._threads) else "STOPPED"
        elif self._threads and not all(t.is_alive() for t in self._threads):
            status = "OFFLINE"
        if status == "LIVE":
            if age is None or age > RECEIVE_STALE:
                status = "STALE"
            elif self._ocr_error == "OCR_UNAVAILABLE":
                status = "VIDEO_ONLY"
            elif self._ocr_error:
                status = "EVENT_ERROR" if self._ocr_error == "EVENT_WRITE_FAILED" else "OCR_ERROR"
        return dict(status=status, last_seen=self.last_seen,
                    frame_age_seconds=round(age, 2) if age is not None else None,
                    preview_age_seconds=round(preview_age, 2) if preview_age is not None else None,
                    frame_width=self.frame_width, frame_height=self.frame_height,
                    frames_received=self.frames_received, reconnect_count=self.reconnect_count,
                    last_error_code=self.last_error_code or self._ocr_error,
                    capture_fps=self._fps, source_relative_lag_seconds=round(self._source_lag,2) if self._source_lag is not None else None,
                    source_clock_status=self._source_clock, backlog_resets=self._backlog_resets, ocr_inference_ms=self._ocr_ms,
                    ocr_frames_skipped=self._ocr_skipped, ocr_outcome=self._ocr_outcome,
                    ocr_matches=list(self._ocr_matches), ocr_expired_results=self._ocr_expired,
                    last_record_ms=self._record_ms, last_db_write_ms=self._db_write_ms,
                    analysis_age_seconds=round(now-self.last_analysis_monotonic, 2) if self.last_analysis_monotonic is not None else None,
                    worker_age_seconds=round(now-self.started_monotonic,2))

    def info(self):
        with self._lock:
            return self._info_locked()

    def jpeg(self):
        with self._lock:
            info = self._info_locked()
            age = info["preview_age_seconds"]
            if info["status"] not in ("LIVE", "VIDEO_ONLY", "OCR_ERROR", "EVENT_ERROR") or age is None or age > RECEIVE_STALE:
                return None
            return self.last_frame


class CameraManager:
    def __init__(self, recognizer: Recognizer, on_match: Callable, permit_token=None):
        self.permit_token=permit_token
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
                worker = CameraWorker(camera, self.recognizer, self.on_match, permit_token=self.permit_token)
                self.workers[ident] = worker
                worker.start()

    def shutdown(self):
        with self._lock:
            for worker in self.workers.values():
                worker.stop()
            self.workers.clear()

    def worker_ids(self) -> list[int]:
        with self._lock:
            return list(self.workers)

    def info(self, camera_id: int) -> dict:
        worker = self.workers.get(camera_id)
        if not worker:
            return {"status": "DISABLED", "last_seen": None,
                    "frame_age_seconds": None, "frame_width": None,
                    "frame_height": None, "frames_received": 0,
                    "reconnect_count": 0, "last_error_code": None,
                    "capture_fps": None, "source_relative_lag_seconds":None, "source_clock_status":"UNVERIFIED", "backlog_resets":0, "ocr_inference_ms": None,
                    "preview_age_seconds": None, "ocr_frames_skipped": 0,
                    "ocr_outcome": "NOT_TESTED", "ocr_matches": [], "ocr_expired_results": 0,
                    "last_record_ms": None, "last_db_write_ms": None,
                    "analysis_age_seconds": None, "worker_age_seconds": None}
        return worker.info()

    def jpeg(self, camera_id: int) -> bytes | None:
        worker = self.workers.get(camera_id)
        return worker.jpeg() if worker else None
