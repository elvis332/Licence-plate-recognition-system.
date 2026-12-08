# Sander Facility Engineering — Parking Access Intelligence

**v4.0.0 — IT integration and observation-only review candidate. Not an automatic gate-control release.** Start with [Valen's bilingual handover](docs/VALEN_HANDOVER_V4.md). SQLite remains the local bench only; the separate SQL management and recognition applications use SanderLPR. The actual EMS session adapter, approved server configuration, and physical commissioning remain required. Historical v0.x notes below are superseded by the v4 handover.
Following Sander IT's prior engineering conventions: React/Vite in frontend/, FastAPI in backend/app/api/, built frontend/dist served via a local frontend service with /api proxy, tests, and a controlled deployment process.

## Current functions
- Bilingual English / Traditional Chinese, professional responsive dashboard, official Sander logo if installed.
- Ordinary USB/IP cameras, connection diagnostics, live image previews, optional RapidOCR plate recognition.
- Authorized vehicles, zones B1 and FRONT, entry/exit directions, event history and image upload tests.
- The initial system is observation-only. **No gate-opening, closing or relay commands exist.**
- Localhost-only passwordless trial; must enable security before corporate LAN deployment.

## Windows PowerShell — start from existing clone

```powershell
cd "C:\Users\Elvis\OneDrive - Energy Focus Inc\Desktop\Sander-LPR"
git pull --ff-only origin feature/deployment-candidate-v0.13
powershell -ExecutionPolicy Bypass -File .\scripts\start_local.ps1
```

The script installs Python dependencies, copies approved Sander branding from the earlier EMS project (where present), installs and builds the React frontend, and starts both local services.

- Dashboard: http://127.0.0.1:5173
- Backend API: http://127.0.0.1:8000
- Requires Python 3.13, Node.js/npm and Internet for initial dependency installation.
- No Node.js is required on a production server when built frontend/dist is provided.

## Manual mode

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
powershell -ExecutionPolicy Bypass -File .\scripts\sync_branding.ps1
cd frontend
npm install
npm run build
cd ..
.\.venv\Scripts\python.exe -m uvicorn backend.app.api.main:app --host 127.0.0.1 --port 8000
```

In another terminal in the project root: .\.venv\Scripts\python.exe -m scripts.serve_frontend

## Logo

frontend/public/sander-logo.png is copied from an IT-approved existing Factory EMS asset via scripts/sync_branding.ps1. A typography-only SANDER fallback appears until the authentic logo is found. The corporate image binary is not committed without internal approval. Rebuild after copying it.

## Code layout

```text
backend/app/api/main.py     FastAPI entry
backend/app/cameras.py      OpenCV video capture and diagnostics
backend/app/recognition.py  Candidate plate OCR
backend/app/storage.py      Isolated local SQLite pilot store
frontend/src/App.jsx       English/Traditional Chinese operations UI
frontend/src/styles.css    Visual design
frontend/dist/             React build for server deployment
scripts/start_local.ps1    Setup and local launcher
scripts/sync_branding.ps1  Official logo synchronization
scripts/serve_frontend.py  Static frontend and same-origin API proxy
docs/ARCHITECTURE.md       Architecture and restrictions
docs/IT_QUESTIONS.md       IT discussion list
tests/                     Backend and safety tests
```

## Critical boundaries

- Never expose LPR_LOCAL_NO_AUTH=true to the factory LAN. The pilot is localhost-only.
- User/role authentication, HTTPS, secure camera network, DB backups, privacy and retention need IT approval before production.
- Camera stream credentials must not enter GitHub. Plate images are processed in memory; events default to indefinite retention; private opt-in crops default to 180 days.
- The B1 rolling shutter exists but is not interfaced. The front barrier is proposed. Both remain hardware-disconnected.
- Real-world Taiwanese plate accuracy and any final gate-controller safety integration are **not commissioned**.
- Camera direction remains UNSPECIFIED until field of view verifies entry versus exit.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pip install pytest httpx
.\.venv\Scripts\python.exe -m pytest -q
cd frontend
npm install
npm run build
```

Automation tests Python 3.11 and 3.13 and compiles the frontend. See docs/ARCHITECTURE.md and docs/IT_QUESTIONS.md.


## v0.5 — configurable camera calibration (independent of hardware brands)

The Cameras screen now supports editing saved camera settings **without exposing stored RTSP passwords**. Configure B1/FRONT, ENTRY/EXIT, enabled/disabled, an optional replacement camera stream, and a rectangular **recognition region** measured as percentages of the image. A turquoise outline shows the ROI on a preview. Video preview stays full-frame, while OCR examines the selected area. Leaving the stream field empty on edit preserves the existing source and credentials. The database upgrade retains all previously configured cameras and their logs.

This allows a future camera replacement or new RTSP stream to be configured without rewriting recognition logic. The underlying ordinary-camera OCR has **not** been field-benchmarked; these are calibration facilities, not proof of recognition accuracy. All physical gate outputs remain disconnected.

## v0.7 Administration and retained history

The Access Events page provides server-side filters, pagination, Taiwan-local date ranges and Excel export (maximum 10,000 matching retained records). Reports distinguish CAMERA and TEST observations and do not claim actual vehicle passages. See docs/ADMINISTRATION.md for named account setup, permission boundaries and audit limitations.

## v0.8 — IT handover candidate
Review docs/VALEN_HANDOVER.md first. The UI now separates translation strings, API client, shared components and administration/history pages. Camera acquisition is isolated in backend/app/devices/camera_source.py. The existing localhost workflow remains available. Server deployment uses independent WinSW services, explicit preflight, and a Windows offline-build/install workflow. No actual Windows installation or offline OCR commissioning is implied. Review on a feature branch before any company deployment.

## v0.9 — modular maintenance and reproducible handover candidate
All main views now live in frontend/src/pages/. FastAPI routes are separated in backend/app/api/routes/; the entry point and API contract remain unchanged. Service diagnostics identify camera IDs and state/error codes. The versioned release builder packages reviewed tracked source and compiled UI with SHA-256 manifest, excluding runtime data. See docs/VALEN_HANDOVER.md and docs/RELEASE.md. Windows offline wheel preparation and physical tests remain separate acceptance steps.

## v0.10 — operational readiness candidate
System Health separates fresh video from successful OCR inference and displays current faults for enabled cameras. Missing workers, stale frames, stale inference and event write failures are visible; disabled cameras do not generate false alarms. This is a current status view, not persistent incident history or external notifications. See docs/OPERATIONS.md for simulated tests and backup recovery drill.

## v0.11 — security and review candidate
Local passwordless HTTP rejects unexpected Host authorities, the bundled web service binds only to loopback, and forwarded headers are stripped at the proxy. Static responses receive security headers. Browser tests use translated navigation labels and verify sign-out. See docs/RELEASE_ACCEPTANCE.md for remaining handover and commissioning requirements.

## Engineering references and simplicity policy
See [AGENTS.md](AGENTS.md), [docs/RESOURCES.md](docs/RESOURCES.md), [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) and [docs/COMMUNICATION_DECISION.md](docs/COMMUNICATION_DECISION.md). Agent skills are development guidance only; no agent tools or MQTT broker are required on the target. The current UI uses bounded HTTP calls and the existing Python/OpenCV/SQLite stack.

Development verification: Node's built-in test runner covers API timeout, cancellation, response errors and CSRF preservation; existing Python tests and Chromium remain mandatory. No new runtime dependencies.

## v0.12 consolidated review candidate
Combines verified UI and maintainability improvements with administrator-only gate policy simulation and offline trajectory research. Read docs/MANAGEMENT_BRIEF.md and docs/IT_IMPLEMENTATION.md for requirements, approvals, testing, and limitations. No physical gate movement and no MQTT.
