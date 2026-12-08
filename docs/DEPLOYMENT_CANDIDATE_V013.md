# v0.13 integrated bench / production migration review

This is NOT a production release. It consolidates the tested cb123c2 camera pipeline into modular v0.12 with ROI, hardened recognition validation, consecutive two-frame tracker (min .80), permission/audit pages, history filtering, deployment scripts, backups and reports. No real gate command is implemented. Fast OCR trades distance coverage for speed; use detail profile for comparisons. Bench SQLite/local accounts stay intact. Back up the bench database before trying a separate candidate; don't migrate synthetic test records into production.

## Valen 2026-12-03 requirements and status
| Requirement | v0.13 status |
|---|---|
| FastAPI / React+Vite | Implemented |
| XlsxWriter | Implemented; formula/URL-safe cells |
| Asia/Taipei yyyy/mm/dd HH:MM:SS | Display implemented |
| Selected language | Existing bilingual selector; status codes technical identifiers |
| SQL Server separate SanderLPR | Migrations and core repository passed isolated SQL Server 2022 test; SQL API factory implemented, actual EMS and runtime wiring pending |
| EMS users/user_sessions reuse; no EMS writes; separate LPR query/admin permission | Schema draft only; contract missing |
| Employee/customer, car/motorcycle, restricted-time permit, deactivate, expiry and audit | Bench UI, additive migration and transaction audit implemented; SQL adapter pending |
| Event retention default unlimited, crop retention 180 days configurable | Bench implemented; explicit old retention settings remain effective; crop capture opt-in, private text crop only; SQL adapter pending |
| Independent recognition process | Optional spawned OCR child plus separately launchable loopback recognition service; Windows service registration and production ingestion still pending |
| Windows services and Gitea / dist committed | Existing scripts; release ZIP builds dist; Gitea release/dist not yet published |
| Front 24h; B1 car and motorcycle existing shutters open during work hours | Three-point inventory, editable B1 schedule and hypothetical evaluation implemented; live camera-to-lane mapping, field hours and controls pending |
| No gate output during pilot | Implemented |
| Accuracy/response / 2-week observation | Not passed or performed |

## IT integration prerequisites
Valen provides redacted exact EMS authentication/session schema, cookie/token/CSRF behavior, admin API contract, user ID type and timezone utility; SQL Server version/ODBC driver, separate DB and least-privilege credentials through approved secret channel; designated initial LPR admin ID; location for protected crop files/ACLs; HTTPS proxy/service account/ports; physical camera/entry confirmation. No password or RTSP secrets in Git. Use real schema rather than inventing EMS password/session logic. SQL migrations 001 and 002 passed a disposable SQL Server 2022 integration test; factory application remains unapproved. NVARCHAR EMS ID is provisional and must match approved mapping. Camera secret reference design requires actual storage integration. Permissions to EMS tables SELECT-only; no direct writes. Management API must require LPR QUERY/ADMIN independently from EMS admin. Do not use the local account API for production. Opt-in `LPR_RECOGNITION_MODE=process` starts a local spawned OCR subprocess, with no external listening socket and one bounded image transfer at a time. It must be benchmarked on Windows; default stays thread for comparison. Full independently supervised recognition service and production storage/auth integration remain pending. The Windows installer calls server preflight, which deliberately refuses production; production mode in API also refused. Do not bypass this guard.

## Pilot release acceptance
1. Compare bench and candidate on existing computer, single camera, no purchase. Record exact SHA/CPU/RAM/transport/resolution/profile/ROI. Compare plate-at-stop-to-record and browser appearance with stopwatch. No extrapolation from receive age.
2. Quick screening: 20 cars and 20 motorcycles daytime and nighttime each; <80% full-plate accuracy stop and adjust placement. Motorcycle rear plate only.
3. Two-week front entrance observation, crop screenshots and result; 200 manually verified Excel rows; include night and rain or explicitly note unverified rain. Exact match only. No physical outputs. Day car >=95%, night >=90%, motorcycle >=85%, zero false authorization, response <=3s. Sub-second is additional optimization goal, not achieved/claimed. If motorcycles fail keep existing process.
4. Confirm exact hardware inventory and manuals; separate independent safety interlocks; no integration until site safety and audit-before-command design validated. Manual and emergency passage independent.
5. Verify database backup/restore, authentication/role revocation, retention, disconnected camera and process failure, Windows service restart, proxy TLS, resource use and release manifest. Valen signs off before Gitea publish or physical deployment.

## SQL Server repository
Install optional requirements-sqlserver.txt for an approved isolated SQL test environment. Migrations 001 and 002 are review-only. The repository refuses any database other than SanderLPR, supports vehicle registration/deactivation, independent LPR roles, and idempotent observation records. It does not authenticate EMS sessions, select the production backend, provision the initial administrator, run cleanup against SQL Server, or expose production endpoints yet. Core repository and migration tests passed on disposable SQL Server 2022; the new SQL API integration tests are separate. No factory database accessed. Once Valen provisions and approves a database, set LPR_SQLSERVER_CONNECTION_STRING through the secure local environment and run python -m scripts.check_sqlserver (read-only). Never commit credentials. No SQL migrations are applied by the checker.

## Independent recognition service bench mode
The default thread mode is unchanged. In an isolated bench environment, configure a unique random shared token in the local .env, set LPR_RECOGNITION_MODE=service, and start `python -m scripts.start_recognition` in a separate terminal before starting management. Both processes must use the same absolute bench DB and crop directory. The service binds only 127.0.0.1 on a distinct port, authenticates every internal request, and owns camera workers. Stop/restart of management does not stop recognition. Service failures appear as unavailable and cannot command equipment. Restart the service to reconcile any saved-but-not-started camera settings. This is not a registered Windows production service; test process crash/restart, resource usage and token ACLs on Windows before commissioning. Production remains blocked.

## SQL management API boundary
The unmounted SQL router factory supports vehicle CRUD/deactivation, history/filter/export, camera configuration using secret reference names only, lane schedules, roles/auditing and permission-checked crop access with an injected private file reader. All operations require a verified EMS identity and current LPR role; writes also require CSRF. No default identity provider grants access. Current UI and recognition service still run on the SQLite bench; SQL camera runtime, SQL retention maintenance, actual EMS adapter and factory commissioning remain pending. No fake production session mechanism has been added.

## Windows three-service bench registration
An administrator can review `scripts/install_services.ps1 -WinSW <approved wrapper> -BenchOnly` for an isolated localhost workstation with a named bench account, three non-EMS ports, persistent shared token, and an absolute non-OneDrive database. It registers LPR-Recognition, LPR-API and LPR-Frontend with automatic failure restart; use -Start only after approval. The standard production path remains blocked. No actual Windows services have been installed or recovery-tested by this change. IT must configure file ACLs, service identity and verify management restart does not stop recognition. Uninstall removes only the three LPR service wrappers and preserves runtime data.
