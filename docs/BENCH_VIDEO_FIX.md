# Bench video fix — experimental v0.3 branch

## Evidence (2026-12-07)
P340 raw OpenCV capture without OCR: 609 and 610 frames, 20.28 FPS, 4512x2512; both final camera timestamp comparisons were 17 seconds behind PC time. This is not a proven end-to-end lag (clock offset unknown). Old dashboard reached roughly 7–8 minutes difference, with some corruption. Old code read, encoded and recognized sequentially. The browser requested a JPEG every 3.5 seconds.

## Changes
One connection, independent acquisition/preview/OCR threads, one replaceable frame slot (consumer references bounded by worker count). Preview encodes at up to 5 FPS; browser fetches the next snapshot after completion and a 200ms delay. It is not continuous MJPEG: the existing proxy reads entire HTTP responses, so a streaming response would need a proxy change. OCR keeps full resolution, takes distinct latest frames at most once per second, keeps two-observation confirmation and 60s cooldown, ignores results aged >5s since local receipt and results across reconnects. These are local ages, not source exposure timestamps. No change to authorization, database schema or gate controls. RTSP open/read timeout requests depend on the OpenCV FFmpeg backend. A hung OCR may delay shutdown; overlapping replacement is refused. This remains a local experimental branch; recognition and capture are threads in the LPR process, not separate production processes as required by Valen.

## References reviewed (not installed or vendored)
- https://skillsmp.com/creators/obra/superpowers/skills-systematic-debugging
- https://skillsmp.com/creators/obra/superpowers/skills-verification-before-completion
- https://skillsmp.com/creators/terminalskills/skills/skills-opencv
- https://skillsmp.com/creators/mindrally/skills/computer-vision-opencv
- https://github.com/blakeblackshear/frigate
- https://docs.frigate.video/configuration/cameras/
- https://docs.frigate.video/configuration/live/
- https://docs.frigate.video/configuration/license_plate_recognition/
- https://docs.frigate.video/frigate/camera_setup/

Frigate separates detection and live display; camera stream sharing and configurable analysis rates inform this design. No Frigate, Docker, MQTT, external installers, or new dependencies introduced. No claim of full Frigate parity.

## Bench acceptance
Keep camera config unchanged, use synthetic plate upright and in focus. Test with one instance, camera OSD synchronized or use a physical stopwatch for true end-to-end latency. Run for 10 minutes; compare video freshness, capture FPS, OCR ms, preview receive age and reconnects. Target no increasing backlog, near raw capture baseline, preview around 3–5 updates/s, actual latency under 1–2s as engineering goal. Measure OCR accuracy and 3s response independently including two-frame confirmation and dashboard polling. Check CPU/memory using Task Manager. If decode still lags, repeat isolated capture and compare lower-res stream and transport; do not treat local receive age as proof of current footage. Do not use real employee data or connect gates. Regression tests simulate slow OCR; hardware performance remains unverified until bench retest.
