import pytest
from backend.app.safety import Evidence,assess

GOOD=dict(mode="SIMULATED_AUTO",exact_plate=True,authorized=True,frame_age_seconds=.5,
absolute_freshness_verified=True,presence_confirmed=True,direction_confirmed=True,
database_committed=True,controller_online=True,feedback_fresh=True,safety_interlocks_ready=True,
prior_request_pending=False,passage_completed=False,recovery_verified=True,required_storage_available=True)

def test_defaults_fail_closed():
    r=assess(Evidence())
    assert not r["simulated_request_permitted"] and not r["command_sent"]

def test_every_condition_passes_only_simulation():
    r=assess(Evidence(**GOOD))
    assert r["simulated_request_permitted"] and not r["control_enabled"] and not r["command_sent"]

@pytest.mark.parametrize("key,value",[
("mode","OBSERVE_ONLY"),("mode","MAINTENANCE"),("exact_plate",False),("authorized",False),
("frame_age_seconds",None),("frame_age_seconds",1.01),("absolute_freshness_verified",False),
("presence_confirmed",False),("direction_confirmed",False),("database_committed",False),
("controller_online",False),("feedback_fresh",False),("safety_interlocks_ready",False),
("prior_request_pending",True),("passage_completed",True),("recovery_verified",False),
("required_storage_available",False)])
def test_individual_failures_block_simulated_request(key,value):
    assert not assess(Evidence(**{**GOOD,key:value}))["simulated_request_permitted"]
