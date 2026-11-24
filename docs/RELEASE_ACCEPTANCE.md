# Release acceptance — Sander LPR

## Software handover milestone
Handover for Valen's review (not factory acceptance) requires:
- Exact candidate commit, review PR, version and source/compiled UI review ZIP.
- Python 3.11/3.13 API tests, React build, real Chromium smoke tests for all roles and bilingual UI, package verification all green on that exact commit.
- Source modules, documented setup, rollback, data backup and restore, no real company data in release archive.
- Clearly documented unresolved risk and installation requirements below.
Do not equate this milestone with permission to connect a controller or deploy to production.

## Before actual deployment
- Valen reviews named accounts, least privilege, HTTPS reverse proxy, network allowlists and service identity; tests Windows services/restarts and offline OCR under the service identity.
- Camera sources currently reside in the standalone SQLite store, potentially containing RTSP credentials. Restrict ACLs and encrypt the database/backups at rest with IT-approved controls; plan encrypted credential storage or approved secret management. No claim of field-level encryption.
- Application audit is not tamper-proof. External access logging, retention and incident response are IT decisions. Third-party native decoder output may expose connection details; restrict logs.
- Verify source dependencies, approved logo, Windows offline wheel/model bundle, and restore drill on target. Linux CI cannot certify Windows.
- Test authorized actual camera streams, representative Taiwan plates and false positives, 24–72-hour operation, recoveries, data protection and non-interference with CCTV.
- Gate actuation is explicitly out of scope and disabled; hardware safety and engineering authorization are independent.
