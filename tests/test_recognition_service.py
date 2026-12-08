from fastapi.testclient import TestClient
from types import SimpleNamespace
from backend.app import storage
from backend.app.recognition_service import make_app
from backend.app.recognition_link import RemoteCameras, ServiceUnavailable
from backend.app import recognition_link

class FakeManager:
    def __init__(self):self.started=[];self.stopped=[]
    def restart(self,camera=None,camera_id=None):
        if camera:self.started.append(camera["id"])
        else:self.stopped.append(camera_id)
    def shutdown(self):pass
    def worker_ids(self):return self.started
    def info(self,camera_id):return {"status":"LIVE"}
    def jpeg(self,camera_id):return None

def test_private_independent_service_auth(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"test.db")
    monkeypatch.setenv("LPR_RECOGNITION_SERVICE_TOKEN","A"*40)
    manager=FakeManager()
    engine=SimpleNamespace(available=lambda:True,last_status="OK",last_inference_at=None)
    app=make_app(engine,manager)
    with TestClient(app,client=("127.0.0.1",50000)) as client:
        assert client.get("/internal/status").status_code==403
        headers={"Authorization":"Bearer "+"A"*40}
        assert client.get("/internal/status",headers=headers).json()["status"]=="OK"
        assert client.get("/internal/cameras/1/status",headers=headers).json()["status"]=="LIVE"
        assert client.post("/internal/cameras/1/start",headers=headers).status_code==404
        assert client.post("/internal/cameras/1/stop",headers=headers).json()["ok"]
        assert manager.stopped==[1]
    with TestClient(app,client=("192.0.2.2",50000)) as client:
        assert client.get("/internal/status",headers=headers).status_code==403

def test_remote_failure_is_visible(monkeypatch):
    def unavailable(*args,**kwargs):raise ServiceUnavailable("unavailable")
    monkeypatch.setattr(recognition_link,"read_json",unavailable)
    monkeypatch.setattr(recognition_link,"request",unavailable)
    cameras=RemoteCameras()
    assert cameras.info(1)["status"]=="OFFLINE"
    assert cameras.jpeg(1) is None
    assert cameras.worker_ids()==[]
