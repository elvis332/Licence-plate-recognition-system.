# Sander LPR | IT implementation and acceptance
**Technical review — 2 December 2026 | v0.12 candidate; observation-only**

## System and scope
Two current locations: B1 basement (existing rolling shutter) and front parking (proposed smart barrier). Confirm each lane, equipment order and camera coverage; additional barriers require surveyed access points. Core system: Python 3.13 x64, FastAPI, OpenCV/RapidOCR, SQLite, compiled React/Vite. USB or authorized RTSP/HTTP(S) streams. No mandatory MQTT, no cloud, no runtime Node.js on target, no gate outputs. Frigate and SkillsMP are references in docs/RESOURCES.md.
Data flow: camera → capture/recognition → exact plate authorization → observation records/health → HTTP dashboard. Policy simulation is admin-only, separate from camera events. Optional offline trajectory detector requires approved compatible ONNX model and local video. Candidate direction is not proof of passage.

## Inputs needed from IT / Facilities / installer
| Owner | Required information or decision |
|---|---|
| IT | Camera model, stream URL, read-only account, reachability/VLAN, bandwidth, approved host and resource capacity, separate ports and TLS URL, service account/ACLs, private DB and backup locations, retention, firewall/allowlist, Gitea review and deployment procedure |
| Facilities | Actual entry/exit lane plan, working hours/holidays, eligible vehicles and special privileges, visitor/security rules, manual override and egress procedures, lawful notice and retention approval |
| Qualified installer | Shutter and barrier models, drawings, approved interfaces, position feedback, independent obstruction and presence detection, safe waiting areas, emergency/manual operation, fault and power-loss behavior, hazard assessment and commissioning |
| Procurement | Quotations only after survey and specification approval |

## Installation workflow
1. Review candidate branch and exact CI; import approved code into internal Gitea and review PR. Back up existing data. Keep EMS unchanged.
2. Build on Windows x64/Python 3.13 development PC; run scripts/prepare_offline.ps1 (approved logo, resolved wheels, compiled frontend). Confirm compatible OCR model cache/inference offline; model artifacts are not supplied or certified.
3. Use dedicated folder (proposed C:\SanderLPR), separate private database, example API 8001/UI 5174 subject to IT port review. Reserve EMS 8000/5173. Install _offline/install.ps1; never copy development database/credentials.
4. Set named admin and roles, LPR_LOCAL_NO_AUTH=false, LPR_SECURE_COOKIES=true; keep app loopback behind IT-managed HTTPS. Restrict ACLs and backups, protect RTSP credentials at rest; no field-level encryption claim.
5. Run scripts/check_deployment.py --server as module, install approved WinSW with scripts/install_services.ps1. LPR-API and LPR-Frontend are separate services. Check /api/health, HTTPS login, camera reachability, restore drill and existing EMS health.
6. Pilot with controller physically disconnected. Register vehicles and configure cameras, ROI, simulated policy and special permissions. Run recognition benchmark with approved Taiwan images; use offline tracking evaluation only after model and zone calibration. Never use camera observations alone for safety.
7. Rollback: stop LPR services only, restore prior source/dist and validated DB snapshot offline if needed. Restore into isolated test first. Use scripts/uninstall_services.ps1 to remove only LPR services; preserve EMS.

## Acceptance checklist
| Test | Proposed evidence |
|---|---|
| Software | Python 3.11/3.13, frontend HTTP/build, Chromium role/Chinese/keyboard and policy UI, release ZIP/hash at exact SHA |
| Windows | Install offline, start/restart/power recovery, service permissions, HTTPS, backup restoration |
| Recognition | Consented representative day/night, rain/glare, multiple angles, eligible/ineligible/expired plates, negatives; exact match, precision/recall, false positives, p95 latency; agree thresholds before pilot |
| Tracking | Calibrated zone layout; entry/exit, stopping, reversal, occlusion, two vehicles, dropped frames; compare labeled counts and candidate direction; no verified physical passage claim |
| Reliability | Proposed 24–72h observation; stream loss/recovery, resource use, CCTV recording unaffected |
| Privacy/security | Named roles, restricted records/exports/logs, approved retention, credential and backup protection, review network boundary |
| Gate safety | Independent engineering assessment, tested position/clearance, manual/emergency egress and fault behavior; separate written acceptance before actuation |

Detailed references: VALEN_HANDOVER.md, OPERATIONS.md, RELEASE_ACCEPTANCE.md, FUTURE_GATE_OPERATING_POLICY.md, TRAJECTORY_PILOT.md, COMMUNICATION_DECISION.md, RESOURCES.md. Core v0.11 verified; consolidated v0.12 exact-commit verification is separate. No production deployment or controller connection authorized.
