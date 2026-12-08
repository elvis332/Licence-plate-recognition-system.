"""SQL observation worker adapter, separate from EMS. No gate commands.
Used through explicit dependency injection in an isolated integration host.
"""
from datetime import datetime,timezone
from pathlib import Path
import re
import time
import uuid
from urllib.parse import urlsplit
from . import evidence
from .cameras import CameraManager
from .recognition import Recognizer

class SQLRecognitionRuntime:
    def __init__(self,repo,resolve_secret,crop_dir,recognizer=None):
        self.repo=repo
        self.resolve_secret=resolve_secret
        self.crop_dir=Path(crop_dir)
        if not self.crop_dir.is_absolute():
            raise ValueError("Use a private absolute crop directory")
        if evidence.root(self.crop_dir.parent/"unused.sqlite3")!=self.crop_dir:
            raise ValueError("Set LPR_CROP_DIR to the approved private path")
        self.anchor=self.crop_dir.parent/"unused.sqlite3"
        self.manager=CameraManager(recognizer or Recognizer(),self.record,repo.visitor_permit_token)
        self.config={}
        self.fault_since={}
        self.retry_after={}

    def record(self,plate,zone,direction,camera_id,confidence,jpeg=None):
        name=None
        if evidence.enabled() and jpeg:
            name=evidence.save(self.anchor,jpeg)
        # An ambiguous DB commit must not remove potentially referenced evidence.
        # Orphan reconciliation is a separate IT-approved maintenance task.
        return self.repo.record_observation(uuid.uuid4(),camera_id,plate,confidence,datetime.now(timezone.utc),name,expected_lane=zone,expected_direction=direction)

    def reconcile(self):
        desired={}
        failures=[]
        for config in self.repo.recognition_config():
            ident=config["id"]
            try:
                ref=config["source_secret_ref"]
                if not re.fullmatch(r"[A-Za-z0-9_.-]{1,256}",ref):raise ValueError()
                source=self.resolve_secret(ref)
                if not isinstance(source,str) or urlsplit(source).scheme not in ("rtsp","http","https") or not urlsplit(source).hostname:
                    raise ValueError()
                desired[ident]={**config,"source":source}
            except Exception:
                failures.append(ident)
        # Stop obsolete/invalid cameras before starting replacements. Do not
        # start a second capture when an earlier worker is still stopping.
        for ident in set(self.manager.worker_ids())-set(desired):
            try:
                self.manager.restart(camera_id=ident)
                self.config.pop(ident,None)
            except RuntimeError:failures.append(ident)
        for ident,config in desired.items():
            state=self.manager.info(ident)
            now=time.monotonic()
            age=state.get("worker_age_seconds") or 0
            stalled=age>60 and (state["status"]=="STALE" or
                (state["status"]=="LIVE" and (state.get("analysis_age_seconds") or 0)>60))
            if stalled:self.fault_since.setdefault(ident,now)
            else:self.fault_since.pop(ident,None)
            recover=stalled and now-self.fault_since[ident]>=10
            if self.config.get(ident)!=config or state["status"] in ("DISABLED","STOPPING","STOPPED") or recover:
                if now<self.retry_after.get(ident,0):
                    failures.append(ident)
                    continue
                try:
                    self.manager.restart(camera=config)
                    self.config[ident]=config
                    self.fault_since.pop(ident,None)
                    self.retry_after.pop(ident,None)
                except RuntimeError:
                    self.retry_after[ident]=now+15
                    failures.append(ident)
        if hasattr(self.repo,"sync_alerts"):
            from .operational_alarms import collect
            self.repo.sync_alerts(collect(list(desired.values()),self.manager.info,self.crop_dir,failures))
        return {"configured":len(desired),"configuration_errors":sorted(set(failures))}
    def maintenance(self):
        return self.repo.purge_retention(lambda name:evidence.remove(self.anchor,name))
    def shutdown(self):
        self.manager.shutdown()
