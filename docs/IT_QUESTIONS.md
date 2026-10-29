# Questions for Sander IT / 與資訊部確認事項

1. **Server and deployment / 伺服器與部署** — Can the Facility Access application run as **separate Windows services** with its own directory, service identity, ports and automatic restart? Which host and internal URL should it use?
2. **Network and cameras / 網路與攝影機** — Can the server reach the B1 and front parking **PoE/IP camera VLAN**, and are RTSP/ONVIF, switch ports, static IPs and firewall rules available? May we reuse existing CCTV cameras?
3. **Database and retention / 資料庫與保留期限** — Should LPR have a **separate SQL Server database** or locally managed store? Who approves backups, authorized plate-record access, retention period and Taiwan privacy notices?
4. **Authentication and source control / 權限與版本控管** — Which user roles/SSO should be used, and should the source move through **internal Gitea pull-request review** (like EMS)? Who is the approver for releases?
5. **Existing gate equipment and safety / 既有閘門設備與安全** — Who can provide the B1 shutter controller manual and advise on its supported external opening input, sensors, emergency stop, manual override and the proposed front barrier controller? Who signs off on gate-interface commissioning?
6. **Branding and installation / 品牌與安裝** — Is the existing \`sander-logo.png\` from EMS the approved logo for Facility Engineering applications, and may the release include a prebuilt React \`frontend/dist\` for servers without Node.js?

**Request:** A short IT walkthrough of camera connectivity, host availability and shutter-controller documentation is sufficient to begin an observation-only pilot.
