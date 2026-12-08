from datetime import timedelta
import pytest
from backend.app import storage,gate_simulation as g
from backend.app.safety import Evidence
GOOD=Evidence(mode="SIMULATED_AUTO",exact_plate=True,authorized=True,frame_age_seconds=.5,
absolute_freshness_verified=True,presence_confirmed=True,direction_confirmed=True,
database_committed=True,controller_online=True,feedback_fresh=True,safety_interlocks_ready=True,
prior_request_pending=False,passage_completed=False,recovery_verified=True,required_storage_available=True)

@pytest.fixture(autouse=True)
def db(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"gate.db")
    storage.init_db()

def test_gate_simulation_lifecycle_and_duplicate():
    at=g.now()
    first=g.create("FRONT",GOOD,"admin",at)
    assert first["state"]=="REQUEST_RECORDED" and not first["command_sent"]
    assert g.create("FRONT",GOOD,"admin",at)["state"]=="BLOCKED"
    assert not g.feedback(first["id"],"PASSAGE","admin",at)["accepted"]
    assert g.feedback(first["id"],"OPENED","admin",at)["state"]=="OPEN_CONFIRMED"
    assert g.feedback(first["id"],"PASSAGE","admin",at)["state"]=="COMPLETED"
    assert not g.feedback(first["id"],"OPENED","admin",at)["accepted"]

def test_expiration_and_restart_do_not_replay():
    at=g.now()
    first=g.create("FRONT",GOOD,"admin",at)
    late=g.feedback(first["id"],"OPENED","admin",at+timedelta(seconds=16))
    assert late["state"]=="EXPIRED" and not late["accepted"]
    second=g.create("B1_CAR",GOOD,"admin")
    assert g.recover()==1
    assert g.feedback(second["id"],"OPENED","admin")["state"]=="RECOVERY_CANCELLED"
    assert g.recover()==0

def test_failed_audit_rolls_back_request(monkeypatch):
    def fail(*a,**kw):raise OSError("simulated write failure")
    monkeypatch.setattr(g.accounts,"audit",fail)
    with pytest.raises(OSError):g.create("FRONT",GOOD,"admin")
    assert storage.one("SELECT COUNT(*) AS n FROM gate_simulations")["n"]==0
