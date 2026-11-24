Sander LPR offline deployment
=============================
Build on Windows x64 with Python 3.13 and Node/npm:
  scripts\prepare_offline.ps1 -EmsZip <approved EMS zip>
Copy source + frontend/dist + _offline/wheels + _offline/requirements-verified.txt.
Do not copy .venv, _offline/build-venv, node_modules, .env, data, logs or services.
On target install Python 3.13 and run _offline\install.ps1.
WinSW v2 x64 must be supplied by IT. Do not copy EMS service wrappers.
RapidOCR model files/cache may require additional preparation; offline inference
under the intended service identity is a release gate. Do not claim offline
readiness based solely on successful Python imports.
