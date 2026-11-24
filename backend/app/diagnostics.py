"""Read-only diagnostics; no credentials, images, plates or controller commands."""
from datetime import datetime, timezone

def camera_diagnostics(configured, info):
    counts={"enabled":0,"video_healthy":0,"recognition_healthy":0,"disabled":0}
    alerts=[]
    for camera in configured:
        if not camera["enabled"]:
            counts["disabled"]+=1
            continue
        counts["enabled"]+=1
        state=info(camera["id"])
        status=state["status"]
        age=state.get("analysis_age_seconds")
        frame_age=state.get("frame_age_seconds")
        video=status in ("LIVE","VIDEO_ONLY","OCR_ERROR","EVENT_ERROR") and frame_age is not None and frame_age<=15
        if video:
            counts["video_healthy"]+=1
        if video and status=="LIVE" and age is not None and age<=30:
            counts["recognition_healthy"]+=1
            continue
        # A short startup grace period avoids an immediate false alarm.
        if status=="CONNECTING" and (state.get("worker_age_seconds") or 0)<30:
            continue
        if status=="DISABLED":
            code="WORKER_MISSING"
        elif not video:
            code=state.get("last_error_code") or "VIDEO_UNAVAILABLE"
        elif status=="LIVE":
            code="OCR_STALE"
        else:
            code=state.get("last_error_code") or status
        alerts.append({"camera_id":camera["id"],"name":camera["name"],"zone":camera["zone"],
                       "code":code,"severity":"warning" if video else "critical",
                       "status":status})
    return {**counts,"alerts":alerts,"checked_at":datetime.now(timezone.utc).isoformat(timespec="seconds")}
