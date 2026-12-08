from types import SimpleNamespace
from backend.app.sql_runtime import SQLRecognitionRuntime
import pytest

def test_sql_runtime_reconciles_and_writes_only_through_repository(tmp_path,monkeypatch):
    monkeypatch.setenv("LPR_CROP_DIR",str(tmp_path))
    monkeypatch.setenv("LPR_STORE_CROPS","false")
    records=[]
    cfg=dict(id=1,zone="FRONT",direction="ENTRY",enabled=True,source_secret_ref="front")
    repo=SimpleNamespace(recognition_config=lambda:[cfg],visitor_permit_token=lambda p:None,
        record_observation=lambda *args,**kwargs:records.append(args) or {"id":1},
        purge_retention=lambda remove:{"crops":0,"events":0})
    r=SQLRecognitionRuntime(repo,lambda ref:"rtsp://127.0.0.1/example",tmp_path)
    class Fake:
        def __init__(self):self.ids=[];self.starts=0
        def worker_ids(self):return self.ids
        def info(self,i):return {"status":"LIVE" if i in self.ids else "DISABLED"}
        def restart(self,camera=None,camera_id=None):
            if camera:self.ids.append(camera["id"]);self.starts+=1
            else:self.ids.remove(camera_id)
    r.manager=Fake()
    assert r.reconcile()["configuration_errors"]==[]
    r.reconcile()
    assert r.manager.starts==1
    r.record("ABC1234","FRONT","ENTRY",1,.95)
    assert records[0][1:4]==(1,"ABC1234",.95)
    r.resolve_secret=lambda ref:None
    assert r.reconcile()["configuration_errors"]==[1]
    assert r.manager.ids==[]
