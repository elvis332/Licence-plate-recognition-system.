from pathlib import Path
from scripts.check_deployment import check,settings
import sqlite3
import pytest

@pytest.fixture
def clean_env(monkeypatch):
    for key in ["LPR_API_PORT","LPR_WEB_PORT","LPR_WEB_HOST","LPR_LOCAL_NO_AUTH","LPR_SECURE_COOKIES","LPR_DB_PATH"]:
        monkeypatch.delenv(key,raising=False)

def test_server_preflight_rejects_pilot_and_ems_ports(tmp_path,clean_env):
    (tmp_path/".env").write_text("LPR_LOCAL_NO_AUTH=true\nLPR_API_PORT=8000\nLPR_WEB_PORT=5173\n")
    result=check(tmp_path,server=True)
    assert not result["ok"]
    assert any("passwordless" in s for s in result["issues"])
    assert any("non-EMS" in s for s in result["issues"])

def test_server_preflight_requires_named_admin_and_dist(tmp_path,clean_env):
    db=tmp_path/"isolated.db"
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE users (role TEXT,active INTEGER)")
        con.execute("INSERT INTO users VALUES ('ADMIN',1)")
    (tmp_path/".env").write_text(
        f"LPR_DB_PATH={db.as_posix()}\nLPR_API_PORT=8001\nLPR_WEB_PORT=5174\n"
        "LPR_LOCAL_NO_AUTH=false\nLPR_SECURE_COOKIES=true\nLPR_WEB_HOST=127.0.0.1\n")
    assert not check(tmp_path,server=True)["ok"]
    (tmp_path/"frontend/dist").mkdir(parents=True)
    (tmp_path/"frontend/dist/index.html").write_text("built")
    result=check(tmp_path,server=True)
    assert not result["ok"]
    assert any("PRODUCTION BLOCKED" in issue for issue in result["issues"])

def test_port_collision_rejected(tmp_path,clean_env):
    (tmp_path/".env").write_text("LPR_API_PORT=8001\nLPR_WEB_PORT=8001\n")
    with pytest.raises(ValueError):
        settings(tmp_path)


def test_first_admin_bootstrap_uses_named_account_and_refuses_second(tmp_path,monkeypatch):
    from backend.app import storage
    from scripts.create_admin import provision
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"lpr.db")
    admin=provision("valen","unique-test-password-123")
    assert admin["username"]=="valen" and admin["role"]=="ADMIN"
    assert "password_hash" not in admin
    with pytest.raises(ValueError,match="already"):
        provision("other","unique-test-password-456")

def test_three_service_bench_preflight_does_not_unlock_production(tmp_path,clean_env):
    path=tmp_path/"bench.db"
    with sqlite3.connect(path) as con:
        con.execute("CREATE TABLE users(role TEXT,active INTEGER)")
        con.execute("INSERT INTO users VALUES ('ADMIN',1)")
    (tmp_path/"frontend/dist").mkdir(parents=True)
    (tmp_path/"frontend/dist/index.html").write_text("built")
    (tmp_path/".env").write_text(
        f"LPR_DB_PATH={path.as_posix()}\nLPR_API_PORT=8001\nLPR_WEB_PORT=5174\n"
        "LPR_RECOGNITION_PORT=8002\nLPR_RECOGNITION_MODE=service\n"
        "LPR_RECOGNITION_SERVICE_TOKEN="+"A"*40+"\nLPR_LOCAL_NO_AUTH=false\n")
    result=check(tmp_path,bench_services=True)
    assert result["ok"],result
    assert result["recognition_port"]==8002
    assert not check(tmp_path,server=True)["ok"]
    with (tmp_path/".env").open("a") as f:
        f.write("LPR_RECOGNITION_PORT=8001\n")
    assert not check(tmp_path,bench_services=True)["ok"]

def test_sql_review_preflight_requires_configuration_and_never_unlocks_production(tmp_path,clean_env):
    (tmp_path/"frontend/dist").mkdir(parents=True)
    (tmp_path/"frontend/dist/index.html").write_text("built")
    env=tmp_path/".env"
    env.write_text("LPR_DEPLOYMENT_MODE=integration\nLPR_LOCAL_NO_AUTH=false\n")
    assert not check(tmp_path,integration_review=True)["ok"]
    env.write_text(
        "LPR_DEPLOYMENT_MODE=integration\nLPR_LOCAL_NO_AUTH=false\nLPR_RECOGNITION_MODE=service\n"
        "LPR_API_PORT=8001\nLPR_WEB_PORT=5174\nLPR_RECOGNITION_PORT=8002\n"
        "LPR_RECOGNITION_SERVICE_TOKEN="+"A"*40+"\nLPR_SQLSERVER_CONNECTION_STRING=synthetic-test\n"
        "LPR_EMS_ADAPTER_MODULE=approved_adapter\nLPR_EMS_LOGIN_PATH=/ems/login\n"
        "LPR_STORE_CROPS=true\nLPR_CROP_DIR="+str(tmp_path/"crops")+"\n")
    assert check(tmp_path,integration_review=True)["ok"]
    assert not check(tmp_path,server=True)["ok"]
