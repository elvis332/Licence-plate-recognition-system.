# Future parking gate operating policy — 2026-11-24
Status: design requirement for Facilities and IT review; no hardware outputs, controller commands, or production authorization implemented.

## Purpose and hierarchy
The main security gate / existing B1 rolling shutter secures the site outside normal operating hours. Smart vehicle barriers at each applicable access point handle ordinary vehicle passage. During normal operations the main gate stays open; it does not cycle for every vehicle. Physical layout and equipment at each entrance must be surveyed, including front parking; do not assume all locations have a main gate or identical equipment.

## Vehicle privileges
Separate ordinary barrier eligibility, after-hours main-gate opening privilege, and main-gate operating/closing privilege. Senior management vehicles are an example, not a predefined list. Assign by vehicle, entrance, validity period and role with explicit administrative approval and audit. Ordinary registration does not imply main-gate permission. A recognized plate is not strong proof of a driver's identity; IT/Facilities may require an additional credential for after-hours main-gate operation.

## Operating modes
- Day/open: main gate remains open. Authorized barrier transactions proceed without cycling main gate.
- Restricted/closed: only explicitly privileged access requests can initiate the future approved main-gate sequence. For an exterior main gate followed by an interior barrier, entry order is main gate then barrier; exit order is barrier then main gate. This order is conditional on actual layout and verified vehicle position; it is not a wiring or controller implementation.
- Schedule transitions: schedule may define normal operating periods, but actual gate state must be independently verified. Opening/closing policy and permissions must be confirmed by Facilities. No automatic closure triggered by plate alone. Closing can only be performed by approved local controller logic with independently verified clearance and safety protections. A privileged vehicle's arrival or departure is not by itself proof of a clear passage.
- Unknown state, incomplete passage, sensor failure, conflicting requests, recognition uncertainty, communications failure: inhibit new automatic movement requests; follow manufacturer-approved safe behavior, preserve independent manual and emergency egress. Never trap a vehicle between gates or override fire/emergency procedures.

## Future information requirements
For each lane, determine gate/barrier positions, entry and exit sensing, vehicle-presence and passage detection, position/limit feedback, obstruction safety, emergency/manual override, safe waiting space, and approved controller interface. Camera assignment and plate recognition are observations, not verified vehicle position. Independent certified/appropriate safety hardware and controller logic remain responsible for movement, stopping and closure. No LPR timer or OCR result may substitute for these. Review anti-tailgating, simultaneous arrival/exit, vehicle reversal, loss of power, and evacuation with Facilities and the qualified installer.

## Open decisions
- Normal opening/closing hours and holiday overrides.
- Which vehicle registrations may request main-gate opening and which authorized people may request closure or a mode change.
- Whether after-hours access returns the main gate to its closed secured state after a verified completed passage, or stays open for a defined approved operating period.
- Actual physical order and lane positions at B1 and every additional entrance.
- Safe pedestrian/vehicle emergency egress independent of LPR availability.
- Additional credential and audit requirements.

## Release boundary
Current v0.11 handover branch remains observation-only. This design document is on a separate future-design branch and does not alter the current release or readiness checks. Hardware integration requires Valen, Facilities and qualified installer approval, site risk assessment, manufacturer-supported interfaces and commissioning. No gate command is introduced.

## Simulation implementation
On this separate design branch, Gate policy · simulation stores per-zone hypothetical layout, same-day normal hours, weekdays and date overrides; default layout is UNCONFIGURED. Named administrators configure time-limited vehicle grants tied to the registered plate and entrance. Ordinary vehicle eligibility is independently checked at scenario time. Restricted hours or a closed main gate require main privilege (for two-gate layouts); extra credentials default to required. Position/safety flags are hypothetical only. The output is a conceptual order, never commands. Closure privilege yields independent review only. No live-camera callback, scheduled controller movement, controller address or physical gate API. No automatic merge with v0.11.

## Consolidated candidate v0.12
The simulation is included in the new review candidate, not deployed or merged. Changing plate, owner, expiry, active status or removing entrance eligibility revokes affected main-gate grants. Restore verification checks the new tables; older backups require isolated schema migration before verification against v0.12.
