"""CPU-first OCR on ordinary camera frames. No fabricated plate detections."""
from __future__ import annotations

import os
import math
import re
import threading
from datetime import datetime, timezone
from dataclasses import dataclass, field

import cv2

# Common Taiwanese private-vehicle plate layouts; expand only after field validation.
PLATE_PATTERNS = (
    re.compile(r"^[A-Z]{2,3}[0-9]{3,4}$"),
    re.compile(r"^[0-9]{3,4}[A-Z]{2,3}$"),
)


def normalize_plate(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def is_valid_plate(value: str) -> bool:
    normalized = normalize_plate(value)
    return any(pattern.fullmatch(normalized) for pattern in PLATE_PATTERNS)


@dataclass(frozen=True)
class PlateMatch:
    plate: str
    confidence: float
    evidence_jpeg: bytes | None = field(default=None, compare=False, repr=False)


def text_crop_jpeg(frame, boxes):
    """Tight OCR-text evidence only. No full-frame fallback, no EXIF."""
    try:
        points = [(float(p[0]), float(p[1])) for box in boxes for p in box]
        if not points or not all(math.isfinite(v) for p in points for v in p):
            return None
        h,w=frame.shape[:2]
        x1=max(0,math.floor(min(p[0] for p in points)))
        y1=max(0,math.floor(min(p[1] for p in points)))
        x2=min(w,math.ceil(max(p[0] for p in points)))
        y2=min(h,math.ceil(max(p[1] for p in points)))
        cw,ch=x2-x1,y2-y1
        if cw<16 or ch<8 or not 1.0<=cw/ch<=12 or cw*ch>=.85*w*h:
            return None
        crop=frame[y1:y2,x1:x2]
        scale=min(1.,768/max(cw,ch))
        if scale<1:
            crop=cv2.resize(crop,(max(1,round(cw*scale)),max(1,round(ch*scale))),interpolation=cv2.INTER_AREA)
        ok, jpg=cv2.imencode(".jpg",crop,[cv2.IMWRITE_JPEG_QUALITY,88])
        return jpg.tobytes() if ok and jpg.nbytes<=512*1024 else None
    except (ValueError,TypeError,IndexError,OverflowError,cv2.error):
        return None


class RecognitionUnavailable(RuntimeError):
    pass


class RecognitionError(RuntimeError):
    """Inference engine failed, not merely an unreadable plate."""
    pass


class Recognizer:
    """RapidOCR model is loaded on first use, not on app startup."""

    def __init__(self):
        self._engine = None
        self._lock = threading.Lock()
        self.last_status = "NOT_TESTED"
        self.last_inference_at = None
        self._live_fallback_index = 0

    def available(self) -> bool:
        try:
            import rapidocr  # noqa: F401
            import onnxruntime  # noqa: F401
            return True
        except ImportError:
            return False

    def _get_engine(self):
        if self._engine is None:
            try:
                from rapidocr import RapidOCR
            except ImportError as exc:
                raise RecognitionUnavailable(
                    "OCR not installed; pip install -r requirements-ocr.txt"
                ) from exc
            # Multiple ONNX sessions with unrestricted worker pools can compete
            # with RTSP decoding. Bound CPU use; tune on the actual workstation.
            threads = int(os.getenv("LPR_OCR_THREADS", "2"))
            if not 1 <= threads <= 16:
                raise ValueError("LPR_OCR_THREADS must be 1–16")
            cv2.setNumThreads(2)
            self._engine = RapidOCR(params={
                "EngineConfig.onnxruntime.intra_op_num_threads": threads,
                "EngineConfig.onnxruntime.inter_op_num_threads": 1,
            })
        return self._engine

    @staticmethod
    def _crops(frame, max_candidates=5, proposal_width=None):
        """Whole input plus plate proposals; live mode finds contours on a smaller image."""
        yield frame
        if max_candidates == 0:
            return
        height, width = frame.shape[:2]
        if width < 120 or height < 80:
            return
        proposal = frame
        if proposal_width and width > proposal_width:
            proposal = cv2.resize(frame, (proposal_width, max(1, round(height * proposal_width / width))),
                                  interpolation=cv2.INTER_AREA)
        ph, pw = proposal.shape[:2]
        sx, sy = pw / width, ph / height
        gray = cv2.cvtColor(proposal, cv2.COLOR_BGR2GRAY)
        gray = cv2.bilateralFilter(gray, 7, 55, 55)
        edges = cv2.Canny(gray, 80, 180)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (9, 3))
        edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel)
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        ranked = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            ratio = w / max(h, 1)
            if 2.0 <= ratio <= 6.3 and w >= max(12, 95 * sx) and h >= max(4, 22 * sy) and w < pw * .8:
                ranked.append((w * h, x, y, w, h))
        for _, x, y, w, h in sorted(ranked, reverse=True)[:max_candidates]:
            right, bottom = math.ceil((x + w) / sx), math.ceil((y + h) / sy)
            x, y = int(x / sx), int(y / sy)
            w, h = right - x, bottom - y
            px, py = max(5, int(w * .08)), max(5, int(h * .20))
            yield frame[max(0, y - py):min(height, y + h + py),
                        max(0, x - px):min(width, x + w + px)]

    def recognize_live(self, frame) -> list[PlateMatch]:
        """Limit proposal work, retaining original pixels for OCR and optional bench ROI."""
        roi = os.getenv("LPR_LIVE_ROI", "").strip()
        if roi:
            coords = tuple(float(v.strip()) for v in roi.split(","))
            if len(coords) != 4 or not all(math.isfinite(v) for v in coords):
                raise RecognitionError("INVALID_LIVE_ROI")
            x1, y1, x2, y2 = coords
            if not (0 <= x1 < x2 <= 1 and 0 <= y1 < y2 <= 1):
                raise RecognitionError("INVALID_LIVE_ROI")
            height, width = frame.shape[:2]
            frame = frame[int(y1 * height):math.ceil(y2 * height),
                          int(x1 * width):math.ceil(x2 * width)]
        # Detail profile is available for distant/small plates and accuracy comparison.
        profile = os.getenv("LPR_LIVE_PROFILE", "fast").strip().lower()
        if profile == "detail":
            return self.recognize(frame, max_candidates=3, proposal_width=1600)
        if profile != "fast":
            raise RecognitionError("INVALID_LIVE_PROFILE")
        edge = int(os.getenv("LPR_LIVE_FAST_EDGE", "1280"))
        if not 640 <= edge <= 2560:
            raise RecognitionError("INVALID_LIVE_FAST_EDGE")
        height, width = frame.shape[:2]
        factor = min(1.0, edge / max(height, width))
        reduced = frame if factor == 1.0 else cv2.resize(
            frame, (max(1, round(width * factor)), max(1, round(height * factor))),
            interpolation=cv2.INTER_AREA)
        # One inexpensive OCR pass first. Do not run redundant native proposals
        # if the fast pass already found a valid plate in this single-lane bench.
        matches = self.recognize(reduced, max_candidates=0)
        if matches:
            return matches
        # Preserve a native-pixel recovery path for small or difficult plates.
        # Rotate among at most three candidate crops, one extra OCR pass per frame.
        crops = self._crops(frame, max_candidates=3, proposal_width=1600)
        next(crops, None)  # skip the expensive full native frame in fast mode
        candidates = list(crops)
        if not candidates:
            return []
        index = self._live_fallback_index % len(candidates)
        self._live_fallback_index += 1
        return self.recognize(candidates[index], max_candidates=0)

    def recognize(self, frame, *, max_candidates=5, proposal_width=None) -> list[PlateMatch]:
        if frame is None or getattr(frame, "size", 0) == 0:
            return []
        found: dict[str, float] = {}
        evidence = {}
        capture_evidence = os.getenv("LPR_STORE_CROPS","false").lower() in ("1","true","yes")
        def remember(plate, score, crop, boxes):
            if score > found.get(plate,0):
                found[plate] = score
                if capture_evidence:
                    evidence[plate] = text_crop_jpeg(crop, boxes)
        # The engine is not guaranteed to be re-entrant with multiple camera threads.
        with self._lock:
            try:
                engine = self._get_engine()
            except RecognitionUnavailable:
                self.last_status = "NOT_INSTALLED"
                raise
            except Exception as exc:
                self.last_status = "ERROR"
                raise RecognitionError("OCR_INITIALIZATION_FAILED") from exc
            for crop in self._crops(frame, max_candidates=max_candidates, proposal_width=proposal_width):
                try:
                    # RapidOCR 3.x accepts OpenCV's BGR numpy array directly.
                    result = engine(crop)
                except Exception as exc:
                    self.last_status = "ERROR"
                    raise RecognitionError("OCR_INFERENCE_FAILED") from exc
                if result is None or result.txts is None:
                    continue
                if (result.scores is None or result.boxes is None or
                        len(result.txts) != len(result.scores) or len(result.txts) != len(result.boxes)):
                    self.last_status = "ERROR"
                    raise RecognitionError("OCR_RESULT_INCOMPLETE")
                candidates = []
                for text, score, box in zip(result.txts, result.scores, result.boxes):
                    score = float(score)
                    if math.isfinite(score) and .60 <= score <= 1.0:
                        candidates.append((str(text), score, box))
                for text, score, box in candidates:
                    plate = normalize_plate(text)
                    if is_valid_plate(plate) and score >= .70:
                        remember(plate, score, crop, [box])
                # OCR sometimes splits a plate into letter and number groups.
                for i, (text_a, score_a, box_a) in enumerate(candidates):
                    for text_b, score_b, box_b in candidates[i + 1:]:
                        try:
                            ya = sum(p[1] for p in box_a) / len(box_a)
                            yb = sum(p[1] for p in box_b) / len(box_b)
                            # Only join spatially adjacent groups, not unrelated signs.
                            ha = max(p[1] for p in box_a) - min(p[1] for p in box_a)
                            hb = max(p[1] for p in box_b) - min(p[1] for p in box_b)
                            h = max(ha, hb, 1)
                            if min(ha, hb) < .5 * h or abs(ya - yb) > .5 * h:
                                continue
                            xa = sum(p[0] for p in box_a) / len(box_a)
                            xb = sum(p[0] for p in box_b) / len(box_b)
                            left, right = (box_a, box_b) if xa < xb else (box_b, box_a)
                            gap = min(p[0] for p in right) - max(p[0] for p in left)
                            if not -.15 * h <= gap <= 1.5 * h:
                                continue
                            combined = text_a + text_b if xa < xb else text_b + text_a
                            plate = normalize_plate(combined)
                            confidence = min(score_a, score_b)
                            if is_valid_plate(plate) and confidence >= .70:
                                remember(plate, confidence, crop, [box_a,box_b])
                        except (IndexError, TypeError, ZeroDivisionError):
                            pass
            self.last_status = "OK"
            self.last_inference_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return [PlateMatch(p, s, evidence.get(p)) for p, s in sorted(found.items(), key=lambda x: -x[1])]
