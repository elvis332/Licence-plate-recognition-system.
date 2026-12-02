import hashlib
import json
import zipfile
import pytest
from scripts.build_release import allowed_source
from scripts.verify_release import verify

def test_release_allowlist_excludes_runtime_data():
    for name in [".env","data/lpr.sqlite3","backend/data/private.json","frontend/node_modules/x.js",
                 "frontend/public/sander-logo.png","_offline/build-venv/a.py","services/LPR-API.exe",
                 "logs/service.txt","../README.md","docs/private.sqlite3"]:
        assert not allowed_source(name),name
    for name in ["AGENTS.md","tests/frontend_api.test.mjs","backend/app/api/main.py","frontend/src/pages/SystemPage.jsx","docs/VALEN_HANDOVER.md",
                 ".env.example","VERSION","_offline/install.ps1"]:
        assert allowed_source(name),name

def test_release_manifest_verification(tmp_path):
    path=tmp_path/"release.zip"
    data=b"approved source"
    manifest={"version":"0.9.0","commit":"test","kind":"source-ui-review","gate_control":False,
              "files":{"README.md":hashlib.sha256(data).hexdigest()}}
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("README.md",data)
        z.writestr("MANIFEST.json",json.dumps(manifest))
    assert verify(path)["version"]=="0.9.0"
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("README.md",b"changed")
        z.writestr("MANIFEST.json",json.dumps(manifest))
    with pytest.raises(ValueError,match="Checksum"):
        verify(path)
