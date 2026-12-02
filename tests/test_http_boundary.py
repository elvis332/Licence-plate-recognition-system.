import pytest
from fastapi.testclient import TestClient
from backend.app import storage
from backend.app.api.main import app
from backend.app.http_boundary import trusted_local_host

def test_exact_host_authorities():
    assert trusted_local_host("localhost:5173",(5173,))
    assert trusted_local_host("127.0.0.1:8000",(8000,))
    for bad in ("evil.example:5173","localhost.evil.example:5173","localhost:9","127.0.0.1","localhost:5173,evil.example"):
        assert not trusted_local_host(bad,(5173,8000))

def test_passwordless_direct_api_rejects_untrusted_host(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"lpr.db")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    monkeypatch.setenv("LPR_API_PORT","8000")
    monkeypatch.setenv("LPR_WEB_PORT","5173")
    with TestClient(app,client=("127.0.0.1",1234),base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/me").status_code==200
        assert client.get("/api/vehicles",headers={"Host":"untrusted.example:8000"}).status_code==403
