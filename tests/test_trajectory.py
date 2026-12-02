import pytest
from backend.app.trajectory import TrajectoryTracker,position
from scripts.replay_trajectories import replay

def rectangle(a,b):
    return [[a,0],[b,0],[b,1],[a,1]]
ZONES={"OUTSIDE":rectangle(0,.33),"BETWEEN":rectangle(.33,.66),"INSIDE":rectangle(.66,1)}
def box(x):
    return [x-.02,.4,x+.02,.5]

def sequence(xs):
    tracker=TrajectoryTracker(ZONES)
    return [r for i,x in enumerate(xs) for r in tracker.observe([box(x)],i*.25)]

def test_ordered_entry_and_exit():
    xs=[.20,.25,.30,.37,.43,.50,.57,.64,.70,.75,.80,.82]
    assert [r["direction"] for r in sequence(xs)]==["ENTRY"]
    assert [r["direction"] for r in sequence(xs[::-1])]==["EXIT"]

def test_stationary_reversal_and_skipped_zone():
    assert sequence([.2]*12)==[]
    assert sequence([.2,.24,.30,.37,.43,.39,.3,.24,.2])==[]
    assert sequence([.2,.22,.7,.72])==[]

def test_gap_and_ambiguity_do_not_infer_passage():
    t=TrajectoryTracker(ZONES)
    t.observe([box(.2)],0)
    t.observe([box(.21)],.2)
    t.observe([box(.23),box(.25)],.4)
    assert not t.tracks
    assert not t.observe([box(.5)],4)
    assert not t.observe([box(.51)],4.2)
    assert not t.observe([box(.64)],4.4)
    assert not t.observe([box(.70)],4.6)
    assert not t.observe([box(.72)],4.8)

def test_bad_input_and_overlap():
    with pytest.raises(ValueError):
        TrajectoryTracker({})
    t=TrajectoryTracker(ZONES)
    with pytest.raises(ValueError):
        t.observe([[0,0,2,1]],0)
    assert position(box(.2),{**ZONES,"BETWEEN":rectangle(0,.66)})=="UNKNOWN"

def test_replay_never_claims_verified_passage():
    xs=[.20,.25,.30,.37,.43,.50,.57,.64,.70,.75]
    result=replay({"zones":ZONES,"frames":[{"time":i*.25,"boxes":[box(x)]} for i,x in enumerate(xs)]})
    assert result["candidate_entries"]==1
    assert result["verified_passages"]==0
    assert result["observation_only"] is True
