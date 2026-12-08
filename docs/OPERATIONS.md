# v0.10 Operational readiness — Valen / Facility Engineering

## Camera health
System Health shows current faults for enabled cameras. Fresh video and successful recent OCR are separate indicators. A missing worker, stale video, stale inference, connection or OCR failure, or event-write error is not a healthy recognition pipeline. Disabled cameras do not generate alarms. A 30-second initial grace period applies when connecting; no enabled cameras means uncommissioned, not a successful installation. Alerts are current snapshots refreshed by the UI, not persistent incident history or external notifications.

## Automated checks
CI tests the actual built UI through the frontend proxy and FastAPI using Chromium with temporary accounts for administrator, operator and viewer. It checks navigation, permission visibility and the language switch. The API tests independently enforce permissions. Simulated capture tests exercise reconnection and temporal confirmation without connecting CCTV, using a fake recognizer. These are not 24-hour camera endurance tests or OCR accuracy tests.

## Recovery
Use the existing backup tool with an IT-approved restricted/encrypted directory, then run:
    python -m scripts.verify_backup <backup.sqlite3>
This restores the backup into an isolated temporary database, checks integrity, required tables and foreign keys, and prints counts only. It never overwrites or starts the live database. For scheduled backups use scripts/run_backup.ps1 -BackupDirectory <approved path> in Windows Task Scheduler under an approved account. The script creates and verifies a new backup; it does not register schedules or delete older copies. IT must approve the frequency, retention, disk capacity, access controls, and actual recovery procedure.

## Acceptance
Real Windows service restart/recovery, target-identity offline OCR inference, TLS and account security, real camera reliability/recognition benchmark, backup recovery in a separate IT test environment, and independent gate safety review remain outstanding. No physical gate command exists.
