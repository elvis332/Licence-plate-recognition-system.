# Sander Electronics | Smart parking access
**Management proposal — 2 December 2026 | v0.12 review candidate**

## Purpose
Improve vehicle access at the Yilan factory with local license plate recognition (LPR), a centralized vehicle register and smart barriers. Reuse existing CCTV and the B1 rolling shutter where technically suitable. Reduce unnecessary main-gate operation and provide traceable access records. Actual savings and recognition accuracy must be measured in the pilot.

## Proposed operation
- Daytime: main gate stays open; authorized vehicles use smart barriers.
- Restricted hours: specially authorized vehicles may request main-gate access. Conceptual order depends on the confirmed lane layout and travel direction. Additional authentication is recommended.
- Example only, assuming the main gate is outside the barrier:
  - Entry: Outside → Main gate → Barrier → Inside.
  - Exit: Inside → Barrier → Main gate → Outside.
- The main gate returns to secured operation only under the approved independent safety controller and verified clearance. Manual and emergency egress remains independent.

## Architecture
Existing compatible CCTV / USB → local Sander LPR (recognition, authorization, records, policy) → bilingual dashboard. Separate future approved gate interface and safety controller. No mandatory MQTT, cloud, specialized LPR camera or new server purchase assumed. Frigate is a research reference, not a required platform.

## Project stages
| Stage | Owner | Deliverable |
|---|---|---|
| Software review | Facilities / IT | Versioned source, dashboard, tests, review package |
| Site survey | Facilities / installer / IT | Camera streams, layout, controller and safety requirements |
| Observation pilot | IT / Facilities | Real recognition and tracking results, reliability and privacy checks |
| Hardware quotation and approval | Management / Procurement | Equipment scope, price and risk assessment |
| Integration and acceptance | Qualified installer / IT / Facilities | Safe, tested system with approved operating rules |

## Management decision requested
Authorize the site survey and observation-only pilot; nominate IT and Facilities owners; approve the intended access policy and privacy approach; request hardware quotations after survey. No installation, procurement amount, savings, or completion date is claimed. Final gate actuation requires separate safety commissioning and written acceptance.

## Status
Core v0.11 and the quality-improvement branch passed CI. v0.12 combines gate-policy simulation and experimental offline trajectory analysis; verify exact candidate CI before handover. No real camera test, Windows commissioning, confirmed hardware compatibility, or physical gate operation has been completed.
