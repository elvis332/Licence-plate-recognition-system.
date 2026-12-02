"""Evaluate consented local images against a CSV manifest; never touches live events."""
from __future__ import annotations
import argparse
import csv
import json
import time
import math
from pathlib import Path
import cv2
import numpy as np
from backend.app.recognition import Recognizer, normalize_plate, is_valid_plate

def evaluate(manifest: Path, recognizer=None):
    """One ground-truth plate per image or blank negative; exact normalized matches."""
    recognizer = recognizer if recognizer is not None else Recognizer()
    root = manifest.resolve().parent
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not {"image", "expected_plate", "condition"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV needs image,expected_plate,condition columns")
        cases = list(reader)
    if not cases:
        raise ValueError("Manifest has no test cases")
    details = []
    for row in cases:
        expected = normalize_plate(row["expected_plate"] or "")
        if expected and not is_valid_plate(expected):
            raise ValueError("Manifest contains an unsupported expected plate")
        image = (root / row["image"]).resolve()
        if not image.is_relative_to(root):
            raise ValueError("Images must be inside the manifest directory")
        started = time.perf_counter()
        predictions = []
        error = None
        try:
            frame = cv2.imdecode(np.fromfile(image, dtype=np.uint8), cv2.IMREAD_COLOR)
            if frame is None:
                raise ValueError("Decode failed")
            predictions = sorted({normalize_plate(m.plate) for m in recognizer.recognize(frame)})
        except Exception:
            error = "IMAGE_OR_INFERENCE_FAILED"
        target, actual = ({expected} if expected else set()), set(predictions)
        details.append({"condition": row["condition"] or "unspecified",
            "positive": bool(expected), "exact": not error and actual == target,
            "tp": len(target & actual), "fp": len(actual - target),
            "fn": len(target - actual), "error": error,
            "latency_ms": round((time.perf_counter()-started)*1000,1)})
    def aggregate(rows):
        tp, fp, fn = (sum(x[k] for x in rows) for k in ("tp","fp","fn"))
        negatives = [x for x in rows if not x["positive"]]
        latencies=sorted(x["latency_ms"] for x in rows)
        return {"p95_latency_ms":latencies[max(0,math.ceil(.95*len(latencies))-1)],
            "cases": len(rows), "positive_cases": sum(x["positive"] for x in rows),
            "negative_cases": len(negatives), "exact_case_rate": sum(x["exact"] for x in rows)/len(rows),
            "precision": tp/(tp+fp) if tp+fp else None,
            "recall": tp/(tp+fn) if tp+fn else None,
            "false_positive_candidates": fp,
            "false_positive_negative_cases": sum(x["fp"]>0 for x in negatives),
            "errors": sum(bool(x["error"]) for x in rows),
            "mean_latency_ms": round(sum(x["latency_ms"] for x in rows)/len(rows),1)}
    return {"overall": aggregate(details), "conditions": {
        condition: aggregate([d for d in details if d["condition"]==condition])
        for condition in sorted({d["condition"] for d in details})},
        "note": "Still-image OCR evaluation only; not a vehicle passage or gate safety benchmark."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = evaluate(args.manifest)
    report = json.dumps(result, indent=2, ensure_ascii=False)
    print(report)
    if args.output:
        args.output.write_text(report+"\n", encoding="utf-8")
    return 2 if result["overall"]["errors"] else 0

if __name__ == "__main__":
    raise SystemExit(main())
