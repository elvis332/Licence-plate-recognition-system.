"""Private local video trajectory pilot. No gate output or operational database."""
import argparse
import json
import math
from pathlib import Path
import cv2
from backend.app.devices.vehicle_detector import LocalVehicleDetector
from backend.app.trajectory import TrajectoryTracker

def evaluate_video(video,detector,zones,max_frames=18000):
    if not video.is_file():
        raise ValueError("Select a local video file, not a network stream")
    tracker=TrajectoryTracker(zones)
    cap=cv2.VideoCapture(str(video))
    frames=entries=exits=0
    reached_limit=False
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or not 0<fps<=240:
            raise ValueError("Video could not be opened with a valid frame rate")
        while frames<max_frames:
            ok,frame=cap.read()
            if not ok:
                break
            observations=tracker.observe(detector.detect(frame),frames/fps)
            entries+=sum(x["direction"]=="ENTRY" for x in observations)
            exits+=sum(x["direction"]=="EXIT" for x in observations)
            frames+=1
        reached_limit=frames==max_frames
    finally:
        cap.release()
    if not frames:
        raise ValueError("No video frames decoded")
    return {"observation_only":True,"frames_processed":frames,
            "candidate_entries":entries,"candidate_exits":exits,
            "verified_passages":0,"frame_limit_reached":reached_limit,
            "note":"No accuracy estimate without manually labeled ground truth."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("video",type=Path)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--zones",type=Path,required=True)
    p.add_argument("--class-id",type=int,action="append",required=True)
    p.add_argument("--input-size",type=int,default=640)
    p.add_argument("--threshold",type=float,default=.6)
    p.add_argument("--max-frames",type=int,default=18000)
    args=p.parse_args()
    if not 1<=args.max_frames<=180000:
        p.error("max-frames must be between 1 and 180000")
    zones=json.loads(args.zones.read_text(encoding="utf-8"))
    detector=LocalVehicleDetector(args.model,args.class_id,args.input_size,args.threshold)
    print(json.dumps(evaluate_video(args.video,detector,zones,args.max_frames),indent=2))

if __name__=="__main__":
    main()
