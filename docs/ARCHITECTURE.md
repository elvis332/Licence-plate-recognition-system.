# Sander Facility Access — Technical architecture

## Same engineering conventions, separate system

This project follows the **structure and deployment practices** of Sander Factory EMS:
- React + Vite in \`frontend/\` (\`src/\`, \`public/\`, compiled \`dist/\`).
- Python FastAPI at \`backend/app/api/main.py\`; start with \`python -m uvicorn backend.app.api.main:app\`.
- Dedicated camera, OCR and persistence modules in \`backend/app/\`, not in a monolithic frontend.
- \`scripts/serve_frontend.py\` serves built frontend and proxies \`/api\` to a loopback FastAPI service; dashboard uses **same-origin** requests.
- \`tests/\` and GitHub Actions for both Python and frontend builds; developer PC builds the UI before a release.
- \`docs/\` records architecture and IT handover decisions; \`sql/\` may be added only after DBA approval of a standalone SQL Server database.

**Never reuse the EMS database, its credentials, its Windows services, or its network ports without explicit IT approval.** This is another application maintained by Facility Engineering.

## Actual project layout

\`\`\`text
backend/
  app/
    api/main.py          API, authentication and service lifecycle
    cameras.py           ordinary USB/RTSP camera acquisition and diagnostics
    recognition.py       candidate plate OCR
    storage.py           standalone local SQLite / future replaceable repository
frontend/
  src/
    App.jsx              responsive EN / 繁體中文 dashboard
    styles.css           design system
    main.jsx             React entry
  public/
    sander-logo.png      copied from approved EMS asset, never imitated
  dist/                  generated with npm run build on developer machine
scripts/
  start_local.ps1        one-command setup + launch on Windows
  sync_branding.ps1      copy existing authorised company logo
  serve_frontend.py      static UI + same-origin /api reverse proxy
tests/                   integration tests
docs/                    architecture and IT questions
\`\`\`

## Operational flow (observation-only)

\`\`\`text
USB / LAN IP camera -> OpenCV capture -> RapidOCR -> validation
   -> observations with camera ID + ENTRY/EXIT/UNSPECIFIED
   -> standalone authorization registry -> informational decision + timestamp
   -> API -> React dashboard
   X no controller output  X no auto-open  X no auto-close
\`\`\`

Two access points: B1 has an existing rolling shutter; FRONT needs a proposed barrier. **Neither is connected to the application.**

## Server deployment principles to confirm with IT

1. Local development: FastAPI bound to \`127.0.0.1:8000\`; built frontend at \`127.0.0.1:5173\`.
2. IT deployment: dedicated \`LPR-API\` and \`LPR-Frontend\` Windows services, separate service identity, firewall scope and new paths/ports to be assigned.
3. Production uses password/SSO, protected HTTPS access, users/roles, backups, and auditable configuration changes. The **local no-login setting MUST be disabled** before LAN deployment.
4. Site's approved Sander logo comes from EMS \`frontend/public/sander-logo.png\`, copied by \`scripts/sync_branding.ps1\`.
5. Keep UTC data timestamps with client presentation in Asia/Taipei; discuss separate event timestamp storage convention with IT before SQL Server migration.
6. Gate operation, industrial controller selection, vehicle-loop/beam sensors, manual release, power-loss state and rolling shutter safety need independent sign-off before integrating hardware.
7. No extra energy monitoring features; EMS and this software remain separate.

## Real-world accuracy / commissioning

This is not a verified Taiwan ANPR product. Measure day/night recognition against authorized, consented test plates; collect false matches, missed plates and recognition latency. Record camera angle, distance, illumination, glare, and approximate vehicle speed before specifying final hardware.


## Code audit hardening (2026-10-30)

- Local passwordless development checks loopback client and rejects cross-site write origins; this **is not** an acceptable replacement for named accounts/HTTPS in production.
- Camera shutdown refuses to replace a capture worker if its old worker did not stop within the bounded join; a timeout now surfaces an error rather than creating a second worker on the same video source. Hardware decoder reads may still block; field soak-testing required.
- Unexpected RapidOCR inference exceptions now surface as failures rather than being interpreted as 'no plate found'; dashboard OCR readiness distinguishes packages installed from successful inference.
- Database filename resolves relative to the application root, not whichever working directory an IT Windows Service starts from; vehicle expiration dates use the factory's UTC+08:00 calendar day.
- Still outstanding: browser end-to-end tests; real Taiwan plate precision/recall benchmark; secure production identities, persistent audit logging, camera credential encryption, tested backups/recovery and industrial hardware certification.


## Camera configuration layer (v0.5)

Camera settings are stored in the **standalone LPR database**, not EMS. The API supports creating and editing USB/RTSP/HTTP(S) sources, entry/exit direction, active state, and a configurable percentage-based plate recognition region of interest (ROI). Existing camera records migrate automatically to full-frame ROI. Live video preview always shows the complete image, with a visible ROI outline; OCR receives only the selected portion. Camera stream credentials are masked in list responses, and an edited source may be left empty to retain them.

**Why this matters:** a camera make/model or RTSP URL change can be handled in settings, without touching the OCR/authorization/website code. Each video stream still requires a real on-site validation. No hardware-controller adapter is enabled in this release.

## v0.7 administration
Named accounts and audit data live in the independent LPR store. ADMIN manages users/cameras, OPERATOR manages vehicle eligibility and exports, VIEWER reads observations only. Account updates revoke prior sessions. Historical filtering and bounded Excel exports are server-side. See docs/ADMINISTRATION.md; application audit records are not tamper-proof and external logging is still needed for production. No physical gate interface exists.
