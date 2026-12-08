"""Private loopback transport between management and independent OCR service."""
import http.client
import json
import os
import re
import cv2
from .recognition import PlateMatch, RecognitionError, RecognitionUnavailable

MAX_IMAGE=8*1024*1024

def settings():
    port=int(os.getenv("LPR_RECOGNITION_PORT","8002"))
    if not 1024<=port<=65535 or port in (int(os.getenv("LPR_API_PORT","8000")),int(os.getenv("LPR_WEB_PORT","5173"))):
        raise ValueError("Recognition service port must be distinct")
    token=os.getenv("LPR_RECOGNITION_SERVICE_TOKEN","")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",token):
        raise ValueError("Configure a unique recognition service token")
    return port,token

class ServiceUnavailable(RuntimeError):
    pass

def request(path,method="GET",body=None,timeout=2):
    port,token=settings()
    connection=http.client.HTTPConnection("127.0.0.1",port,timeout=timeout)
    try:
        connection.request(method,"/internal/"+path,body=body,
                           headers={"Authorization":"Bearer "+token,"Content-Type":"application/octet-stream"})
        response=connection.getresponse()
        content=response.read(MAX_IMAGE+1)
        if len(content)>MAX_IMAGE:
            raise ServiceUnavailable("Recognition response exceeded limit")
        if response.status!=200:
            raise ServiceUnavailable("Recognition service request failed")
        return content
    except (OSError,http.client.HTTPException):
        raise ServiceUnavailable("Recognition service unavailable") from None
    finally:
        connection.close()

def read_json(path,method="GET",body=None,timeout=2):
    try:
        return json.loads(request(path,method,body,timeout))
    except (ValueError,TypeError):
        raise ServiceUnavailable("Invalid recognition service response") from None

class RemoteCameras:
    def engine_status(self):
        return RemoteRecognizer().status()
    def restart(self,camera=None,camera_id=None):
        ident=int(camera["id"] if camera is not None else camera_id)
        if camera is not None and camera["enabled"]:
            read_json(f"cameras/{ident}/start","POST",timeout=8)
        else:
            read_json(f"cameras/{ident}/stop","POST",timeout=8)
    def shutdown(self):
        # Independent service remains running when management stops.
        pass
    def worker_ids(self):
        try:
            return read_json("workers")
        except ServiceUnavailable:
            return []
    def info(self,camera_id):
        try:
            return read_json(f"cameras/{int(camera_id)}/status")
        except ServiceUnavailable:
            return {"status":"OFFLINE","last_error_code":"RECOGNITION_SERVICE_UNAVAILABLE"}
    def jpeg(self,camera_id):
        try:
            return request(f"cameras/{int(camera_id)}/frame.jpg")
        except ServiceUnavailable:
            return None

class RemoteRecognizer:
    def status(self):
        try:
            return read_json("status")
        except ServiceUnavailable:
            return {"installed":False,"status":"SERVICE_UNAVAILABLE","last_inference_at":None}
    def available(self):
        return self.status()["installed"]
    @property
    def last_status(self):
        return self.status()["status"]
    @property
    def last_inference_at(self):
        return self.status()["last_inference_at"]
    def recognize(self,frame):
        ok,jpg=cv2.imencode(".jpg",frame,[cv2.IMWRITE_JPEG_QUALITY,95])
        if not ok or jpg.nbytes>MAX_IMAGE:
            raise RecognitionError("TEST_IMAGE_TOO_LARGE")
        try:
            result=read_json("recognize","POST",jpg.tobytes(),timeout=30)
        except ServiceUnavailable:
            raise RecognitionUnavailable("Independent recognition service unavailable") from None
        return [PlateMatch(m["plate"],m["confidence"]) for m in result["matches"]]
