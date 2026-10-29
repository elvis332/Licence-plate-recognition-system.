# Sander | License Plate Recognition System
### Facility Engineering · 車牌辨識暨停車場門禁管理系統

A **standalone** local-first license plate recognition (LPR/ANPR) pilot for Sander. This is **not part of the Energy Management System (EMS)**. It reads ordinary USB or IP camera streams, identifies candidate Taiwanese license plates using computer vision and OCR, checks a local vehicle authorization registry, and logs observations through a bilingual management dashboard.

> **Version 0.1 — OBSERVE ONLY / 僅監測模式.** No software-to-gate output exists. Neither the basement rolling shutter nor the proposed front parking barrier can be opened or closed by this application.

## What is included

- Bilingual **English / Traditional Chinese (Taiwan)** admin UI.
- Two zones: **B1** existing basement rolling shutter and **FRONT** proposed barrier gate.
- Register, edit, remove, enable/disable vehicles; per-zone access and optional expiry.
- Configure ordinary **USB (camera index 0–10)** or **RTSP / HTTP(S)** IP video sources that the server can reach.
- In-memory camera snapshots; automatic sampling with **two observations within 12 seconds** and **60-second per-plate deduplication** before logging live events.
- Optional maintained RapidOCR 3.x / ONNX Runtime CPU model, OpenCV contour cropping, and supported plate format checks.
- Image upload test, authorization preview, live camera snapshots, history and dashboard counts.
- Local SQLite, no camera images written to disk, logged events tagged LIVE or TEST, retention cleanup (30 days by default).
- **Localhost-only pilot without a password by default**; optional password-protected sessions, CSRF checking, cookie protection and bounded login retries for later deployment.

**Important limitations:** This is a genuine functional prototype, **not yet a production-grade Taiwan ANPR system**. OCR accuracy varies by camera angle, distance, motion blur, plate format, light and reflections. OpenCV contours are a first-stage heuristic, not a trained license plate detector. Some legal Taiwanese plate categories and special plates are not yet supported. No recognition benchmark or physical gate interface has been verified. It must remain observation-only during field testing.

## Quick start — Windows PowerShell

Your installed **Python 3.13** is supported. Open PowerShell in the repository root:

~~~powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
~~~

Open **http://127.0.0.1:8000** on the **same PC**. **There is no login for the local pilot.** No PowerShell activation script is required, so execution policy does not interfere. If you already created an older .env, you can keep it; local pilot access is the default. Keep the real .env out of GitHub. Do not use `--host 0.0.0.0` for this no-password mode.

**Install without OCR**, for UI/camera/database work only:

~~~bash
python -m pip install -r requirements.txt
~~~

The interface will state that OCR is unavailable and still allow camera previews and vehicle administration. To recognize images and automatic camera plates, install **requirements-ocr.txt**; first inference may load the OCR models. Use the image upload test to check actual accuracy before expecting live plate events.

## Connect a normal camera

1. Open the local dashboard (no password in pilot mode); go to **Cameras / 攝影機**, then **Add camera / 新增攝影機**.
2. Select B1 or FRONT. For a webcam directly connected to the PC running Python, enter **0** (or another detected index).
3. For an existing IP camera, supply the video stream URL the **server machine** can access, e.g. **rtsp://192.168.1.50/stream**. The correct path depends on the camera model.
4. Watch the live frame and status. If OCR is installed, test a clear still plate image before continuous recognition.
5. Register authorized vehicles; observe events under **Recognition history / 辨識紀錄**.

**Keep cameras and server on a trusted facility network.** Camera stream URLs may contain passwords; these are stored in the local database, not returned to the dashboard. Restrict access to the database directory and avoid placing camera URLs or credentials in GitHub.

## Software architecture

~~~text
Normal USB/IP Camera(s)
      |     (OpenCV VideoCapture; in-memory preview)
      v
Local Python FastAPI service
      |---- RapidOCR + candidate crops + plate normalization
      |---- Confirm matching plate in consecutive scans
      |---- SQLite authorized-vehicle registry
      |---- Decision: AUTHORIZED / DENIED (informational)
      |---- SQLite event log (LIVE / TEST)
      v
English / 繁體中文 browser dashboard

B1 rolling shutter: NO CONTROL CONNECTION
Front parking barrier: NOT INSTALLED / NO CONTROL CONNECTION
~~~

The system evaluates eligibility, not gate movement. Gate control will require a **separate safety-reviewed phase**: inspect installed shutter/barrier controllers and the manufacturer's documentation; verify isolated inputs, beam/loop obstruction sensors, emergency stop, manual override, vehicle position, power-loss behavior, anti-tailgating logic, and independent close limits. A software recognition match is **never** sufficient for a safe closing command.

## API (authenticated except login and health)

| Endpoint | Purpose |
|---|---|
| POST /api/login, GET /api/me, POST /api/logout | Administrator session |
| GET/POST /api/vehicles, PUT/DELETE /api/vehicles/{id} | Vehicle registry |
| GET/POST /api/cameras, DELETE /api/cameras/{id} | Camera registry |
| GET /api/cameras/{id}/frame.jpg | In-memory snapshot |
| GET /api/overview, GET /api/events | Statistics and history |
| POST /api/recognition/image | Image upload recognition (TEST log) |
| POST /api/decisions/preview | Authorization-only simulation |
| GET /api/health | Minimal health check |

In local passwordless mode, API access is allowed only from the loopback client. Once password mode is enabled, authenticated write endpoints require **x-csrf-token**, obtained from login or /api/me. The browser UI manages this automatically. Session cookies use HttpOnly and SameSite=Strict; set **LPR_SECURE_COOKIES=true** behind HTTPS.

## Privacy and deployment

- Default event retention is **30 days** (configurable: 1–365). Images are processed transiently and are not archived. Denied plates are recorded, so access to logs should be restricted.
- Run the no-password mode on **127.0.0.1 only**: authenticated APIs reject non-loopback clients in that mode. Do not port-forward or publicly expose the server, and do not run a reverse proxy that forwards remote clients as loopback while no-login mode is enabled. For LAN use, set `LPR_LOCAL_NO_AUTH=false`, configure `LPR_ADMIN_PASSWORD` (12+ characters), and deploy behind an authenticated **HTTPS reverse proxy** with network restrictions and secure cookies.
- The local pilot has no login; optional password mode offers one shared administrator and in-memory sessions. Add named users, role-based access, backups, audit of administrative changes, and formal data protection review before deployment to staff/public parking.
- Verify applicable Taiwan personal data rules, collection notices, purpose limitation, and retention with the facility operator.
- Camera streams and OCR are processed locally. This project does not contact a cloud ANPR API.

## Validation

~~~bash
python -m pip install -r requirements.txt pytest httpx
python -m pytest -q
~~~

The GitHub Actions workflow runs unit and API smoke tests. These tests **do not verify optical accuracy, camera hardware, live streams or safe operation of physical gates**.

## Next field-engineering steps

1. Survey basement and front parking camera positions, lighting, network and lane geometry.
2. Capture **consented or permitted** example plates in daylight and at night; measure read rate, latency, and false reads.
3. Improve Taiwanese plate detector and patterns using measured mistakes rather than guessed performance.
4. Review privacy policy, user permissions, retention and production deployment.
5. Separately verify manufacturer-approved gate-controller and safety interfaces; only then propose a physical control integration.

**Project owner:** Sander Facility Engineering / 三得電子設施工程

## Facility-specific engineering improvements

This standalone repository contains no EMS or lighting-control modules. The camera, OCR, vehicle registry, diagnostic and authorization-test components are all relevant to commissioning the parking system and are retained.

- Cameras can be assigned ENTRY, EXIT or UNSPECIFIED direction. Do not infer direction without a verified physical camera position.
- Camera status exposes frame age, image dimensions, frame count and reconnections, and refuses stale previews.
- Existing databases migrate automatically without deleting registered vehicles or records; older observations retain UNSPECIFIED direction.
- GET /api/access-points documents the two physical entrances as not connected, with control_enabled=false. No gate-actuation endpoint exists.
- Next: verify hardware camera feeds and plate accuracy under daylight/night conditions, then engineer safe access-controller interfaces independently of OCR.
