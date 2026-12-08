import pytest
from backend.app import storage,operational_alarms as a
def test_alarm_episodes_deduplicate_clear_and_reopen(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"alarms.db")
    storage.init_db()
    for current in ({"camera:1:OFFLINE":"critical"},{"camera:1:OFFLINE":"critical"},{},{"camera:1:OFFLINE":"critical"}):
        with storage.db() as c:a.sync_sqlite(c,current)
    rows=storage.rows("SELECT * FROM operational_alerts ORDER BY id")
    assert len(rows)==2 and rows[0]["cleared_at"] and not rows[1]["cleared_at"]
def test_camera_fault_and_storage_monitor(tmp_path,monkeypatch):
    monkeypatch.setenv("LPR_MIN_FREE_MB","999999999999")
    report=a.collect([{"id":1,"name":"test","zone":"FRONT","enabled":True}],lambda ident:{"status":"OFFLINE"},tmp_path)
    assert report["system:LOW_STORAGE"]=="critical"
    assert any(k.startswith("camera:1:") for k in report)
