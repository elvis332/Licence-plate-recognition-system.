# Historical handover v0.11 — superseded

**Do not follow the old SQLite server instructions.** The current handover is [VALEN_HANDOVER_V4.md](VALEN_HANDOVER_V4.md).

# Sander LPR v0.11 — Valen IT handover
## Reference and scope
Based on uploaded Factory EMS Developer Guide v0.3 (2026-10-07, Valen),
Factory EMS Handover v2.0, and the actual EMS source layout/service scripts.
This is a separate LPR application, not a new EMS module. No EMS files,
database, IP addresses, passwords, services or live-device configuration
were copied. No gate output exists.
## Review map
- frontend/src/messages.js, i18n.js, api.js: translations, time labels, same-origin API.
- frontend/src/components/: common UI, event table, camera card.
- frontend/src/pages/: one module per dashboard, cameras, vehicles, history, accounts and system view.
  App.jsx is the navigation shell, shared state and edit dialogs.
- backend/app/devices/camera_source.py: read-only USB/IP acquisition adapter.
- backend/app/cameras.py: lifecycle, preview and tracking orchestration.
- backend/app/recognition.py, tracking.py: OCR and confirmation.
- backend/app/storage.py, accounts.py, reports.py: isolated SQLite, auth and exports.
- backend/app/api/main.py: application composition, middleware, lifecycle and static files.
- backend/app/api/routes/: auth, accounts, cameras, vehicles, history, reports, recognition, system.
- backend/app/api/security.py and runtime.py: permission dependencies, sessions and shared camera runtime.
- scripts/check_deployment.py: preflight; start_api.py and serve_frontend.py:
  separate local processes; WinSW install/uninstall; offline preparation.
## Installation review (Valen only)
1. Import feature branch into company Gitea, review PR and decide database
   backend, service account and server paths. Existing production EMS stays untouched.
2. Build with Python 3.13 x64 and Node on the developer PC. Import the exact
   approved logo using python -m scripts.import_branding "<EMS zip>".
   Run scripts/prepare_offline.ps1 for wheels, resolved dependency list and dist.
   These are build instructions, not a supplied wheel bundle or tested offline deployment.
3. Install into a separate non-OneDrive folder such as C:\SanderLPR. Do not
   copy .venv, secrets or live data from development. Copy approved built dist and
   offline wheel bundle. Run _offline/install.ps1 on target.
4. Choose distinct ports (example API 8001 / UI 5174; verify they are free).
   Set LPR_API_PORT=8001, LPR_WEB_PORT=5174, LPR_WEB_HOST=127.0.0.1,
   LPR_LOCAL_NO_AUTH=false, LPR_SECURE_COOKIES=true and an absolute private
   LPR_DB_PATH. Reserve EMS ports 8000/5173. Provision first named administrator directly on the target using the
   interactive script: .\.venv\Scripts\python.exe -m scripts.create_admin
   (services stopped; prompts for password without command-line exposure).
   Do not expose the bootstrap or passwordless application to the network.
5. IT configures ACLs: WinSW runs LocalService with read/execute on LPR code,
   read .env, modify permissions on separate LPR DB, logs and OCR cache.
   Restrict credentials/backup access. Shared LocalService identity is a baseline,
   not an isolation boundary; choose dedicated identity if required.
   IT supplies approved WinSW v2 x64 and HTTPS reverse proxy to LPR UI loopback.
6. Run python -m scripts.check_deployment --server; resolve every reported issue.
   Register via scripts/install_services.ps1 -WinSW "<approved exe>".
   Start only after approvals, using Start-Service LPR-API,LPR-Frontend.
   No service is installed or restarted by CI. No firewall/ACL changes by scripts.
7. Check http://127.0.0.1:8001/api/health and the HTTPS URL; verify named login,
   export, local camera preview and independent EMS health. Restart only LPR
   services after approved release. Review logs/services for failures.
8. Back up database before updates using scripts.backup_database, and test
   restore on isolated instance. Configure IT scheduler and retention for backups.
   For rollback: stop LPR services, restore previous source/dist and if necessary
   pre-upgrade DB snapshot in a controlled maintenance window. Never restore
   over active SQLite WAL files. Uninstall only with uninstall_services.ps1.
## Acceptance still pending
Actual Windows service installation/ACL checks, HTTPS login, offline OCR model
inference, real camera endurance/accuracy, backup restore drill, and IT privacy
and security approval. No automatic gate operations or changes to EMS.

## Versioned handover
On a clean reviewed checkout, run python -m scripts.build_release --output release/ to create a review ZIP from tracked allowlisted source plus the compiled frontend. It excludes local secrets, databases, logs, photos and service binaries. For the offline Windows candidate, use --offline after prepare_offline.ps1; this requires the approved logo, resolved requirements and wheels. Each ZIP contains a manifest of file SHA-256 hashes, version and source commit, with an external ZIP SHA-256 file. Verify using python -m scripts.verify_release <zip>. The review ZIP is not an offline install package. Review logs/services: camera messages contain ID, state and error code, never intentionally include source URL or plate text. Underlying third-party native library output may still contain sensitive information; IT must restrict logs. Actual Windows recovery and offline OCR inference remain acceptance gates.

## v0.10 operational checks
See docs/OPERATIONS.md for live diagnostics, simulation tests and isolated backup recovery checks. Browser smoke testing is an explicit CI stage. Windows services and real CCTV remain uncommissioned. The original feature branch name is retained for review continuity.

Read docs/RELEASE_ACCEPTANCE.md before handover. The bundled proxy must bind to 127.0.0.1 in all modes; IT manages TLS and host validation externally. Never expose the passwordless pilot through an external reverse proxy.
