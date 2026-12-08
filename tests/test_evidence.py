import cv2
import numpy as np
from fastapi.testclient import TestClient
from backend.app import storage
from backend.app.recognition import text_crop_jpeg
from backend.app.api.main import app

def test_crop_is_bounded_and_not_full_frame():
    frame=np.zeros((100,200,3),dtype=np.uint8)
    frame[20:40,30:130]=255
    jpg=text_crop_jpeg(frame,[[[30,20],[130,20],[130,40],[30,40]]])
    crop=cv2.imdecode(np.frombuffer(jpg,dtype=np.uint8),cv2.IMREAD_COLOR)
    assert crop.shape[:2]==(20,100)
    assert crop.mean()>240
    assert text_crop_jpeg(frame,[[[0,0],[200,0],[200,100],[0,100]]]) is None

def test_crop_storage_auth_and_expiration(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,"DB_PATH",tmp_path/"isolated.db")
    monkeypatch.setenv("LPR_CROP_DIR",str(tmp_path/"crops"))
    monkeypatch.setenv("LPR_STORE_CROPS","true")
    monkeypatch.setenv("LPR_CROP_RETENTION_DAYS","180")
    monkeypatch.setenv("LPR_RETENTION_DAYS","0")
    monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
    jpg=text_crop_jpeg(np.zeros((100,200,3),dtype=np.uint8),[[[30,20],[130,20],[130,40],[30,40]]])
    with TestClient(app,base_url="http://localhost:8000",client=("127.0.0.1",50000)) as client:
        event=storage.log_event("ABC1234","B1",.95,evidence_jpeg=jpg)
        assert event["has_crop"] and "crop_name" not in event
        url="/api/events/"+str(event["id"])+"/crop.jpg"
        assert client.get(url).content==jpg
        assert "crop_name" not in client.get("/api/events/live").json()[0]
        monkeypatch.setenv("LPR_LOCAL_NO_AUTH","false")
        assert client.get(url).status_code==401
        monkeypatch.setenv("LPR_LOCAL_NO_AUTH","true")
        storage.execute("UPDATE events SET occurred_at=?",("2000-01-01T00:00:00+00:00",))
        assert client.get(url).status_code==404
        assert storage.purge_crops()==1
        assert not list((tmp_path/"crops").glob("*.jpg"))
        assert storage.one("SELECT crop_status FROM events")["crop_status"]=="EXPIRED"
        assert len(storage.rows("SELECT * FROM events"))==1
