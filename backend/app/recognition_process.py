"""Opt-in, bounded local OCR subprocess for observation-only bench comparison.

A private inherited pipe carries metadata, not camera credentials. One shared
memory image per call is unlinked in the parent. No network listener, queue,
controller action, or SQL write exists in the child.
"""
from __future__ import annotations

import importlib.util
import multiprocessing as mp
from multiprocessing.shared_memory import SharedMemory
import threading
import time

import numpy as np

from .recognition import Recognizer, PlateMatch, RecognitionUnavailable, RecognitionError


def _serve(pipe, factory):
    engine = factory()
    try:
        while True:
            try:
                message = pipe.recv()
            except EOFError:
                break
            if message is None:
                break
            name, shape, live = message
            shared = None
            frame = None
            try:
                shared = SharedMemory(name=name)
                frame = np.ndarray(shape, dtype=np.uint8, buffer=shared.buf)
                frame.flags.writeable = False
                matches = engine.recognize_live(frame) if live else engine.recognize(frame)
                response = ("OK", [(m.plate, float(m.confidence), m.evidence_jpeg) for m in matches],
                            engine.last_inference_at)
            except RecognitionUnavailable:
                response = ("NOT_INSTALLED", [], None)
            except Exception:
                response = ("ERROR", [], None)
            finally:
                del frame
                if shared is not None:
                    shared.close()
            pipe.send(response)
    except (EOFError, BrokenPipeError, OSError):
        pass
    finally:
        pipe.close()


class ProcessRecognizer:
    """One serial OCR child; bounded calls, restart after failure, no old frame queue."""

    def __init__(self, *, factory=Recognizer, timeout=20.0):
        self._factory = factory
        self._timeout = float(timeout)
        if not 0 < self._timeout <= 30:
            raise ValueError("OCR timeout must be within (0,30] seconds")
        self._ctx = mp.get_context("spawn")
        self._lock = threading.Lock()
        self._closing = threading.Event()
        self._process = None
        self._pipe = None
        self.last_status = "NOT_TESTED"
        self.last_inference_at = None

    def available(self):
        return all(importlib.util.find_spec(name) is not None for name in ("rapidocr", "onnxruntime"))

    @property
    def process_pid(self):
        return self._process.pid if self._process and self._process.is_alive() else None

    def reset(self):
        with self._lock:
            if self._process is not None:
                self._dispose()
            self._closing.clear()
            self.last_status = "NOT_TESTED"
            self.last_inference_at = None

    def _dispose(self):
        # Called only while holding the lock. Do not reuse a pipe after timeout.
        pipe, process = self._pipe, self._process
        self._pipe = self._process = None
        if pipe is not None:
            pipe.close()
        if process is not None:
            process.join(.15)
            if process.is_alive():
                process.terminate()
                process.join(1)
            if process.is_alive():
                process.kill()
                process.join(1)
            if not process.is_alive():
                process.close()

    def _start(self):
        if self._process and self._process.is_alive():
            return
        self._dispose()
        parent, child = self._ctx.Pipe(duplex=True)
        process = self._ctx.Process(target=_serve, args=(child,self._factory),
                                    name="sander-lpr-ocr", daemon=True)
        try:
            process.start()
        except Exception:
            parent.close()
            raise
        finally:
            child.close()
        self._pipe, self._process = parent, process

    def recognize(self, frame):
        return self._call(frame, False)

    def recognize_live(self, frame):
        return self._call(frame, True)

    def _call(self, frame, live):
        if frame is None or not getattr(frame, "size", 0):
            return []
        if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3 or frame.shape[0]*frame.shape[1]>20_000_000:
            raise RecognitionError("INVALID_FRAME")
        # Never queue another image behind an existing inference indefinitely.
        if not self._lock.acquire(timeout=self._timeout):
            raise RecognitionError("OCR_PROCESS_BUSY")
        shared = None
        try:
            if self._closing.is_set():
                raise RecognitionError("OCR_PROCESS_STOPPING")
            self._start()
            shared = SharedMemory(create=True, size=frame.nbytes)
            view = np.ndarray(frame.shape, dtype=np.uint8, buffer=shared.buf)
            view[:] = frame
            del view
            self._pipe.send((shared.name, tuple(frame.shape), live))
            deadline = time.monotonic() + self._timeout
            while True:
                remaining = deadline-time.monotonic()
                if self._closing.is_set() or remaining<=0:
                    raise RecognitionError("OCR_PROCESS_TIMEOUT")
                if self._pipe.poll(min(.1,remaining)):
                    status, matches, stamp = self._pipe.recv()
                    break
                if not self._process.is_alive():
                    raise RecognitionError("OCR_PROCESS_EXITED")
            self.last_status = status
            if status=="NOT_INSTALLED":
                raise RecognitionUnavailable("OCR not installed in worker")
            if status!="OK":
                raise RecognitionError("OCR_PROCESS_INFERENCE_FAILED")
            self.last_inference_at = stamp
            return [PlateMatch(plate, score, evidence) for plate,score,evidence in matches]
        except RecognitionUnavailable:
            raise
        except Exception as exc:
            self.last_status = "ERROR"
            self._dispose()
            if isinstance(exc, RecognitionError):
                raise
            raise RecognitionError("OCR_PROCESS_FAILED") from None
        finally:
            if shared is not None:
                shared.close()
                try:
                    shared.unlink()
                except FileNotFoundError:
                    pass
            self._lock.release()

    def close(self):
        self._closing.set()
        # Active caller observes closing while polling and releases the lock.
        with self._lock:
            self._dispose()
