from backend.app.stream_clock import StreamClock

def test_relative_clock_detects_increasing_backlog():
    c=StreamClock()
    for i in range(100):
        assert not c.update(i*.05,i,20)
    assert c.state=="RELATIVE_OK" and c.lag<.01
    assert not c.update(7,100,20)
    assert c.state=="BACKLOG"
    assert c.update(7.6,101,20)

def test_frozen_pts_unverified_not_false_zero_lag():
    c=StreamClock()
    for i in range(100):
        assert not c.update(i*.05,0,20)
    assert c.state=="UNVERIFIED" and c.lag is None

def test_timestamp_discontinuity_requests_reconnect():
    c=StreamClock()
    c.update(0,100,20)
    c.update(1,120,20)
    assert c.update(2,0,20)
    assert c.state=="DISCONTINUITY"

def test_clock_does_not_claim_absolute_latency():
    c=StreamClock()
    for i in range(100):
        assert not c.update(1000+i*.05,100+i,20)
    assert c.state=="RELATIVE_OK" and c.lag<.01
