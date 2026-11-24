"""recognition API routes."""
from __future__ import annotations

from typing import Literal

import cv2
import numpy as np
from fastapi import Depends, File, Form, HTTPException, UploadFile

from pydantic import BaseModel
from ... import storage
from ...recognition import RecognitionUnavailable, RecognitionError, is_valid_plate, normalize_plate
from ..runtime import recognizer
from ..security import require_operator

from fastapi import APIRouter

router = APIRouter()

class PreviewInput(BaseModel):
    plate: str
    zone: Literal["B1", "FRONT"]

@router.post("/api/decisions/preview")
def preview_decision(data: PreviewInput, session=Depends(require_operator)):
    plate = normalize_plate(data.plate)
    if not is_valid_plate(plate):
        raise HTTPException(422, "Plate does not match supported patterns")
    return {"plate": plate, "zone": data.zone, "decision": storage.decision(plate, data.zone),
            "gate_command_sent": False}

@router.post("/api/recognition/image")
async def recognize_image(
    file: UploadFile = File(...), zone: Literal["B1", "FRONT"] = Form("B1"),
    session=Depends(require_operator),
):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "JPEG, PNG or WebP image required")
    payload = await file.read(6 * 1024 * 1024 + 1)
    if len(payload) > 6 * 1024 * 1024:
        raise HTTPException(413, "Maximum image size is 6 MB")
    if not payload:
        raise HTTPException(422, "Image is empty")
    try:
        frame = cv2.imdecode(np.frombuffer(payload, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error:
        raise HTTPException(422, "Unable to decode image") from None
    if frame is None:
        raise HTTPException(422, "Unable to decode image")
    if frame.shape[0] * frame.shape[1] > 20_000_000:
        raise HTTPException(413, "Image dimensions are too large")
    try:
        from starlette.concurrency import run_in_threadpool
        matches = await run_in_threadpool(recognizer.recognize, frame)
    except RecognitionUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    except RecognitionError:
        raise HTTPException(503, "OCR engine failed; review service logs and configuration") from None
    # Test uploads are flagged TEST and never counted as live gate observations.
    results = [storage.log_event(match.plate, zone, match.confidence, source_kind="TEST")
               for match in matches]
    return {"matches": results, "gate_command_sent": False, "image_stored": False}

