"""Independent observation-only recognition service. Never expose to a LAN."""
import asyncio
import logging
import hmac
import ipaddress
import os
from contextlib import asynccontextmanager

import cv2
import numpy as np
from fastapi import FastAPI, Depends, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool

from . import storage
from .cameras import CameraManager
from .recognition import Recognizer, RecognitionUnavailable, RecognitionError
from .recognition_link import settings,MAX_IMAGE


def record_plate(plate,zone,direction,camera_id,confidence,evidence_jpeg=None):
    return storage.log_event(plate,zone,confidence,camera_id,"CAMERA",direction,evidence_jpeg=evidence_jpeg)


def make_app(recognizer=None,manager=None,sql_runtime=None):
    engine=sql_runtime.manager.recognizer if sql_runtime else recognizer or Recognizer()
    cameras=sql_runtime.manager if sql_runtime else manager or CameraManager(engine,record_plate,storage.visitor_permit_token)

    @asynccontextmanager
    async def lifespan(app):
        settings()
        task=None
        stop=asyncio.Event()
        if sql_runtime:
            if os.getenv("LPR_DEPLOYMENT_MODE")!="integration":
                raise RuntimeError("SQL worker requires explicit integration mode")
            await asyncio.to_thread(sql_runtime.reconcile)
            async def watchdog():
                elapsed=0
                while not stop.is_set():
                    try:
                        await asyncio.wait_for(stop.wait(),5)
                        break
                    except asyncio.TimeoutError:
                        pass
                    try:
                        await asyncio.to_thread(sql_runtime.reconcile)
                        elapsed+=5
                        if elapsed>=3600:
                            await asyncio.to_thread(sql_runtime.maintenance)
                            elapsed=0
                    except Exception:
                        logging.getLogger("sander-lpr.recognition").error("SQL_WORKER_MAINTENANCE_FAILED")
            task=asyncio.create_task(watchdog())
        else:
            if os.getenv("LPR_DEPLOYMENT_MODE","bench")!="bench":
                raise RuntimeError("Production service not yet accepted")
            storage.init_db()
            for camera in storage.rows("SELECT * FROM cameras WHERE enabled=1"):
                cameras.restart(camera=camera)
        try:
            yield
        finally:
            stop.set()
            if task:
                await task
            cameras.shutdown()

    app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)

    def internal_auth(request:Request):
        try:
            port,token=settings()
            local=request.client is not None and ipaddress.ip_address(request.client.host).is_loopback
        except ValueError:
            raise HTTPException(503,"Service configuration unavailable") from None
        if not local or not hmac.compare_digest(request.headers.get("Authorization",""),"Bearer "+token):
            raise HTTPException(403,"Internal service only")

    @app.middleware("http")
    async def private_response(request,call_next):
        response=await call_next(request)
        response.headers["Cache-Control"]="no-store"
        response.headers["X-Content-Type-Options"]="nosniff"
        return response

    @app.get("/internal/status",dependencies=[Depends(internal_auth)])
    def status():
        return {"installed":engine.available(),"status":engine.last_status,"last_inference_at":engine.last_inference_at}

    @app.get("/internal/workers",dependencies=[Depends(internal_auth)])
    def workers():
        return cameras.worker_ids()

    @app.get("/internal/cameras/{camera_id}/status",dependencies=[Depends(internal_auth)])
    def camera_status(camera_id:int):
        return cameras.info(camera_id)

    @app.get("/internal/cameras/{camera_id}/frame.jpg",dependencies=[Depends(internal_auth)])
    def frame(camera_id:int):
        jpg=cameras.jpeg(camera_id)
        if not jpg:
            raise HTTPException(503,"Frame unavailable")
        return Response(jpg,media_type="image/jpeg")

    @app.post("/internal/cameras/{camera_id}/stop",dependencies=[Depends(internal_auth)])
    def stop(camera_id:int):
        if sql_runtime:raise HTTPException(409,"Use SQL camera configuration")
        try:
            cameras.restart(camera_id=camera_id)
        except RuntimeError:
            raise HTTPException(409,"Camera is still stopping") from None
        return {"ok":True}

    @app.post("/internal/cameras/{camera_id}/start",dependencies=[Depends(internal_auth)])
    def start(camera_id:int):
        if sql_runtime:raise HTTPException(409,"Use SQL camera configuration")
        camera=storage.one("SELECT * FROM cameras WHERE id=?",(camera_id,))
        if not camera or not camera["enabled"]:
            raise HTTPException(404,"Enabled camera not found")
        try:
            cameras.restart(camera=camera)
        except RuntimeError:
            raise HTTPException(409,"Camera is still stopping") from None
        return {"ok":True}

    @app.post("/internal/recognize",dependencies=[Depends(internal_auth)])
    async def recognize(request:Request):
        data=bytearray()
        async for chunk in request.stream():
            if len(data)+len(chunk)>MAX_IMAGE:
                raise HTTPException(413,"Image too large")
            data.extend(chunk)
        try:
            frame=cv2.imdecode(np.frombuffer(data,dtype=np.uint8),cv2.IMREAD_COLOR)
        except cv2.error:
            raise HTTPException(422,"Invalid image") from None
        if frame is None or frame.shape[0]*frame.shape[1]>20_000_000:
            raise HTTPException(422,"Invalid image")
        try:
            matches=await run_in_threadpool(engine.recognize,frame)
        except (RecognitionUnavailable,RecognitionError):
            raise HTTPException(503,"Recognition failed") from None
        return {"matches":[{"plate":m.plate,"confidence":m.confidence} for m in matches]}

    return app

app=make_app()
