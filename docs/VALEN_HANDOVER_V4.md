# Sander LPR v4.0.0 — Valen IT integration handover
# 三得車牌辨識系統 v4.0.0 — IT 整合交接

**Release classification: observation-only integration candidate. No physical gate output.**
**版本用途：僅監測整合候選版，未啟用任何實體閘門控制。**

## 1. Scope / 交接範圍
Based on Valen's 2026/12/03 technical requirements. This repository implements the independent LPR software, SQL-backed management, separate recognition process, visitor workflow, operational alarm journal, and bench-only safety/transaction simulation. It does not alter Factory EMS. It is ready for IT review, not unattended operational use.
依據 Valen 2026/12/03 技術要求開發：獨立車牌系統、SQL 管理程式、獨立辨識行程、訪客管理、運轉警報及本機故障安全模擬。不修改 Factory EMS。可進入 IT 審查及整合，尚不可無人值守正式控制閘門。

| Item 項目 | Delivered 已提供 | Site acceptance 尚須確認 |
|---|---|---|
| Python/FastAPI, React/Vite, XlsxWriter | Source, compiled UI review artifact; selected-language interface, Taiwan timestamps | Approved branding, exact EMS time utility compatibility |
| SanderLPR SQL Server | Migrations 001–005, data/API/recognition adapters, isolated SQL Server 2022 tests | Valen provisions DB, restricted account, real server connectivity |
| EMS identity | Fail-closed provider contract; separate QUERY/ADMIN; no production local login | Actual users/user_sessions/require_admin and session/CSRF adapter; EMS admin account API contract |
| Vehicles | Exact plate, owner/type, vehicle type, scope, restricted access, expiry, soft deactivation, audit | Validate actual policy and import approved records only |
| Visitors | Reception request, timed approval, revocation, B1 allocation, taxi/delivery front-only | Reception roles, real parking count, notification destination; verified single-use passage needs sensors |
| Evidence | Private OCR-text crop file, permission-checked retrieval, configurable expiry and cleanup | Privacy approval, ACLs, storage/backup; crop quality acceptance |
| Services | Independent management, recognition and frontend; WinSW review installer, config reconciliation, alarms | Windows installation, service identity, restart and recovery drill |
| Safety | Fail-closed simulation with durable request, timeout, feedback and restart cancellation in SQLite bench | Real controller, trusted inputs, production command journal and independent hardware interlocks |
| Access points | FRONT, B1_CAR, B1_MOTO; schedules, no control | Physical count/location and work hours; B1 shutters open at work hours |
| Recognition | TCP RTSP, latest-frame buffer, CPU tuning, source backlog diagnostics | Accuracy, absolute latency, rain/night, endurance, CPU/RAM |

## 2. Architecture / 系統架構
- LPR-Frontend: compiled React, localhost 5174 (example); forwards /api to independent LPR-API.
- LPR-API: localhost 8001 (example); SQL management; approved EMS identity provider; no standalone production password or EMS table write.
- LPR-Recognition: localhost 8002 (example); private bearer token, reads camera configuration from SanderLPR, resolves approved secrets, writes observation records and crop references. Configuration reconciliation every five seconds; recovery is bounded and never starts a second capture while the old worker is stopping.
- SanderLPR: separate SQL database. Credentials and camera sources outside Git. User identifiers are provisional NVARCHAR(128) until EMS type mapping confirmed.
- Physical gate equipment is disconnected. No relay/PLC commands exist.

三個獨立 Windows 服務：前端、管理 API、辨識服務。SQL 資料庫獨立；不寫入 EMS。上述連接埠僅為範例，需 IT 確認。實體設備尚未整合。

## 3. Required from Valen / 請 Valen 提供
1. Current EMS authentication implementation or redacted contract: exact user ID type, users/user_sessions fields, expiry/revocation, cookie/token rules, CSRF, require_admin and account management API. No password or live secret in Git.
2. SQL Server instance/ODBC version, separate SanderLPR database, approved least-privilege LPR credentials; EMS users and sessions SELECT-only where needed. Designate initial verified EMS administrator ID.
3. Approved EMS login/management URLs and reverse-proxy routing. Confirm cookie domain/path, HTTPS, host validation, and independent LPR permissions; existing EMS admin alone must not gain access. Direct EMS account create/edit/deactivate delegation requires the actual API contract; current SQL UI links to the approved EMS account page, not a duplicate account system.
4. Private crop/model/log/backup folders and service identity; confirm ACLs and backup policy; no OneDrive. Confirm original Sander logo and offline model/wheel requirements.
5. Camera VLAN reachability, authorized RTSP credentials, front/B1 camera-to-lane mapping, actual shutter/barrier controllers, B1 work hours and guest parking capacity.

請提供 EMS 最新登入與帳號 API 規格、SQL 連線與權限、首位車牌管理員、HTTPS 與反向代理設定、服務身分及資料夾權限、攝影機網段與現場設備。請透過公司核准的保密管道提供連線資訊，不要將密碼放入 Git。

## 4. Integration sequence / 整合步驟
1. Review exact Git commit and CI results. Import reviewed source and matching compiled frontend/dist into company Gitea; Valen controls publication. Do not install the previous SQLite server handover.
2. On development PC build frontend with Node and prepare approved Windows Python dependencies/model cache. Review ZIP: python -m scripts.build_release --output release; verify: python -m scripts.verify_release <zip>. CI artifact contains source + compiled UI + SHA-256 manifest. Offline Windows wheels are a separate approved build; not bundled by default.
3. Back up the approved database if existing. Valen creates SanderLPR and applies sql/001 through 005 in order, with migration privileges separated from service privileges. Never execute against SanderFactoryEMS. Review SQL scripts; no automatic migration on service start.
4. Implement the EMS adapter as an approved local module exposing create_provider(). Returned provider must implement verify(request) -> VerifiedIdentity(user_id, csrf) or None; user_exists(user_id) -> bool. Verify active/non-revoked sessions and correct CSRF semantics with real EMS. Do not trust caller-provided user IDs, headers, or test cookies. Actual EMS logout/account management remain delegated to EMS; no independent password logic. Provision first LPR ADMIN via approved IT operation after verifying EMS ID.
5. Configure private .env from the commented integration section of .env.example; LPR_DEPLOYMENT_MODE=integration, local no-auth=false, independent service, distinct ports, token, SQL connection, approved adapter module, login route, private crop directory and named camera secret references. Enable screenshots only after privacy approval. No physical outputs.
6. On an approved isolated integration workstation, run:
   - python -m scripts.check_sqlserver
   - python -m scripts.check_deployment --integration-review
   - scripts/install_services.ps1 -WinSW "<approved WinSW executable>" -SqlIntegrationReview
   - Start services only after approval, separately; monitor logs and health. The default --server path remains intentionally blocked. No service install performed by CI. Installer's LocalService is a provisional baseline; IT must assess service account, ACLs and proxy.
7. Validate unauthenticated denial, current-role checks, EMS session revocation, SQL access scopes, no EMS writes, frontend, visitor permission and screenshots. Restart LPR management without interrupting recognition; stop/start recognition and test recovery. Verify network, storage, alert acknowledgement, backups/restore. Do not enable automatic gate commands.
8. Complete site acceptance below; record exact build, configuration and results.

## 5. Site acceptance / 現場驗收
| Test 測試 | Acceptance 驗收標準 |
|---|---|
| Quick screening | 20 cars and 20 motorcycles, each day and night; <80% whole-plate accuracy stop and adjust camera |
| Front entrance trial | 2 weeks observation only, 200 manually reviewed records with crop evidence |
| Cars daytime/night | >=95% / >=90% exact full plate |
| Motorcycles | >=85%; rear plate; if below threshold preserve existing method |
| Incorrect authorization | Zero unregistered vehicles classified authorized; no fuzzy matches |
| Stop-to-result latency | <=3 seconds; additional sub-second optimization goal, not verified |
| Conditions | Night/rain; explicitly record rain unverified if none |
| Resource usage | Record CPU and RAM on actual computer; use for host sizing |
| Endurance | No increasing source delay, repeated reconnect or motion corruption; absolute source age independently checked |
| Failure drills | Camera/network/DB/worker/power outage, full storage, restart, expired requests; no replay |
| Hardware commissioning | Separate approved phase; independent interlocks, manual/emergency egress and feedback, audit-before-command |

## 6. Remaining boundaries / 尚未完成的整合項目
No actual EMS credentials/session adapter, EMS API account mutation integration, SQL production permission audit, company Gitea publication, Windows installation, backup/restore drill on company SQL, absolute camera latency or physical tests have been completed. No real intercom/button, external message delivery, confirmed passage/single-use grant consumption, or automatic opening/closing exists. The B1 allocation counter is reservations, not measured occupancy. Gate transaction simulator is a software-only journal; it must not be treated as the production control layer. No guarantee of actual OCR performance; text crops are not guaranteed whole plate boundaries. No full power-outage safety without independently approved hardware. Production acceptance remains Valen/site engineering responsibility, not a green CI status.

尚未完成：實際 EMS 驗證與帳號 API、公司 SQL 權限測試、Gitea 上架、Windows 服務實裝、公司備份還原、現場辨識與安全測試、實體對講機與閘門回饋、外部通知、實際通行確認。B1 為預約配置非實際車位占用。所有自動控制均保持停用。
