# Sander LPR — software commissioning checklist

## Hardware-independent readiness (v0.6)
- Configure actual authorized RTSP/USB source, verify main stream and ROI.
- Consecutive-frame confirmation requires two observations at >=0.80 OCR score, with a 12-second maximum gap; cooldown 60 seconds per plate per camera. These are pilot settings, not a calibrated probability of correct recognition.
- Confirm missing observations, OCR errors and reconnects reset the pending sequence; database write failures are reported.
- IP streams request FFmpeg 5-second open/read timeouts; actual Windows driver behavior requires testing.
- ROI overlay must agree with the full preview and preserve aspect ratio.

## Local still-image benchmark
Prepare a private folder outside GitHub containing consented photos and manifest.csv.
Columns: image,expected_plate,condition. Expected plate is one ground-truth target or blank for no plate. Use conditions such as day, night, glare, angle, negative. Each image path is relative to the manifest folder. Never send real plates/photos to GitHub.
Run from project root:
    .\.venv\Scripts\python.exe -m scripts.evaluate_recognition C:\private\lpr-test\manifest.csv --output C:\private\lpr-test\result.json

Reports exact-case accuracy, candidate precision/recall, false positives, errors and latency by condition without adding access events. This is not a moving-vehicle or direction benchmark. Failed inference counts as a failed case, not a successful negative. Define acceptance criteria before independent held-out evaluation.

## Continuous operation
- Run a 24–72 hour actual camera soak test; record outages, recovery, latency and missed vehicle passages.
- Under IT supervision disconnect and reconnect the camera network; verify state and no stale frame treated as a new detection.
- Verify no overlapping capture worker and no duplicate votes.
- Confirm existing CCTV is unaffected.

## Backup and security
    .\.venv\Scripts\python.exe -m scripts.backup_database --output C:\approved-backups\lpr-2026-11-24.sqlite3

SQLite online backup includes committed WAL records and integrity check; output never overwrites existing files. Backups contain plate data and saved camera credentials. Use restricted/encrypted storage and test recovery on an isolated system. Named users, RBAC, persistent audit logs, encrypted credentials and HTTPS remain production release gates. Keep the password-free pilot localhost-only. No hardware output or gate command exists.
