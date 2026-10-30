# B1 parking access — photographed site survey (provisional)
**Sander Facility Engineering | 2026-10-30 | v0.1 survey record**

**Evidence:** Engineer-supplied photographs of an underground parking ramp, entrance, shutter operating station, open electrical enclosure, indication light and optical device. The original photos remain in the conversation; images are **not** uploaded to the source-code repository.

## Verified by visual inspection only

| Proposed equipment ID | Observed physical item | Confidence | Outstanding identification |
|---|---|---|---|
| B1-GATE-01 | Existing rolling-shutter entrance above sloped basement ramp | High | Operator/motor make, model, limits, input diagram, approval for external access |
| B1-CTRL-01 | Control enclosure containing terminal blocks, wired relay, timer and 15 A breaker marking | High for visible parts | Electrical schematic, rated supply, relay functions, actual terminals and functional tests |
| B1-TIMER-01 | DELIXI time-delay relay labelled JSZ3 (full variant unreadable) | Medium | Exact variant, contact/coil ratings, purpose and timing |
| B1-RELAY-01 | Plug-in relay with illuminated red LED, apparent CKCTINNER lettering | Medium | Full part number, coil voltage, contact assignment and use |
| B1-BREAKER-01 | Device marked 15 A inside enclosure | High for marking | Type/rating confirmation, circuit served and isolation procedure |
| B1-PB-01 | Lockable pushbutton station: UP triangle / STOP circle / DOWN triangle | High | Hardwired schematic and manual override sequence |
| B1-BEACON-01 | Red/green stack indicator marked LTE-1101, AC220V on label | High for model/voltage marking | State meaning and circuit mapping (do not infer from lamp colours) |
| B1-OPT-01 | Red optical dual-aperture device beside yellow door frame | Medium | Manufacturer/model: may be safety photoeye / sensor; function and wiring unverified |
| B1-CCTV-01 | Dome-style camera visible near basement ceiling/entry corridor | Medium | IP/analog, stream access, resolution, angle, installation permissions |
| B1-LAMP-01 | Green indicator over the ramp shutter entry | High for visible lamp | Meaning (open/clear/traffic release) unverified |

## Engineering interpretation — not evidence of compatibility

- The existing shutter has its own physical controls and an electrical control enclosure. This **does not** establish a safe third-party dry-contact input or a permitted controller interface.
- The photographed red optical device **cannot be assumed** to be an obstruction-protection sensor until its model, mounting geometry and commissioning tests are documented.
- The existing CCTV dome might be suitable for *overview* footage, but no image shows it producing legible approaching car plates. Do not purchase replacement cameras until network stream and plate pixel density are tested.
- The B1 ramp has a sloping approach and an interior turn/traffic area. Select a plate reading point with a near-front-facing view **before** the shutter, clear stopping space and minimal glare. Confirm vehicle approach direction at the site.
- A single camera cannot automatically prove both entry and exit: use separately validated views or an engineered directional event method.
- No approved electrical wiring, control-terminal mapping, motor rating or sensor functional validation has been provided.

## Safety findings and restrictions

- **Enclosure is visibly open**, exposing screw terminals/wired components; a 15 A device and a labelled AC220V beacon are visible. Treat everything as potentially energized. No probing, jumper testing, manual wire additions or direct relay switching by unqualified people.
- The open enclosure contains dust/debris at its base; ask the authorized electrical maintenance technician to check enclosure condition, cable entries, strain relief, covers, labeling and cleanliness during a controlled inspection.
- All existing wired controls, emergency stop functions, shutter motion limits and obstruction protection must continue to operate independently of our IT/server application.
- **Software remains observation-only.** No external gate relay or PLC module is permitted yet, and no automated *closing* function is proposed.

## Immediately useful field tasks

1. Request **clear photos of the operator/motor model plate and the enclosure's approved wiring diagram**, taken by authorized maintenance personnel with the enclosure secured/de-energized as appropriate.
2. Ask facility maintenance to identify the **red optical sensor** and its test/inspection record; confirm if there are beam/loop/edge sensors and their physical coverage.
3. Ask IT for the **existing dome camera** make/model, network type and approved RTSP/ONVIF access. Request a controlled daylight and night test of permitted plate samples.
4. Measure the **vehicle stopping/recognition point**, camera mounting distance, camera angle, cabling path, lighting at night and whether ingress/egress share the same lane.
5. Establish safety-approved control integration requirements and a local manual release/fail-safe strategy separately from OCR decisions.

## Proposed architecture pending confirmation

```text
[Ordinary PoE IP camera: B1 approach] --Ethernet/PoE--> [IT-approved switch/VLAN]
                                                     |
                                                     v
                                               [Separate LPR server]
                                               OpenCV/OCR/authorization
                                               event record + diagnostics
                                                     |
                                                     v
                                               [Bilingual dashboard]

[Shutter motor / existing control] ----- NO CONNECTION FROM LPR SOFTWARE
[Physical STOP/UP/DOWN station] -------- remains independent
[Red optical device / beacon] --------- wiring/functions pending verification
```

**Site status:** Survey evidence captured; hardware interface not validated; camera suitability not verified; physical gate control not authorized. Do not present site as commissioned.
