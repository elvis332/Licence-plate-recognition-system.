"""Offline detector-observation replay; does not open cameras or control gates."""
import argparse
import json
from pathlib import Path
from backend.app.trajectory import TrajectoryTracker

def replay(data):
    tracker=TrajectoryTracker(data["zones"])
    result=[]
    for frame in data["frames"]:
        result.extend(tracker.observe(frame["boxes"],float(frame["time"])))
    return {"observation_only":True,"verified_passages":0,
            "candidate_entries":sum(r["direction"]=="ENTRY" for r in result),
            "candidate_exits":sum(r["direction"]=="EXIT" for r in result),
            "observations":result}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if args.input.stat().st_size>20_000_000:
        raise SystemExit("Replay file exceeds 20 MB")
    result=json.dumps(replay(json.loads(args.input.read_text(encoding="utf-8"))),indent=2)
    print(result)
    if args.output:
        args.output.write_text(result+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
