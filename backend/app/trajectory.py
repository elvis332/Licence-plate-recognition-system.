"""Conservative, observation-only association of detector boxes. No hardware I/O.

Coordinates normalized to [0,1]. A track is not a verified physical vehicle.
Ambiguous assignments invalidate affected tracks, rather than guessing.
"""
from dataclasses import dataclass, field
import math

POSITIONS = ("OUTSIDE", "BETWEEN", "INSIDE")

def validate_box(box):
    if len(box) != 4 or not all(math.isfinite(x) for x in box):
        raise ValueError("Expected four finite normalized coordinates")
    x1,y1,x2,y2=box
    if not (0<=x1<x2<=1 and 0<=y1<y2<=1):
        raise ValueError("Box must be inside frame")
    return tuple(box)

def center(box):
    return ((box[0]+box[2])/2, (box[1]+box[3])/2)

def point_in_polygon(x,y,polygon):
    inside=False
    for i,(ax,ay) in enumerate(polygon):
        bx,by=polygon[(i+1)%len(polygon)]
        if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax:
            inside=not inside
    return inside

def position(box,zones):
    x=(box[0]+box[2])/2
    y=box[3]
    matches=[name for name,poly in zones.items() if point_in_polygon(x,y,poly)]
    return matches[0] if len(matches)==1 else "UNKNOWN"

@dataclass
class Track:
    box: tuple
    last: float
    stable_zone: str="UNKNOWN"
    pending_zone: str="UNKNOWN"
    votes: int=0
    journey: list=field(default_factory=list)
    reported: bool=False

@dataclass
class TrajectoryTracker:
    zones: dict
    max_distance: float=.15
    max_gap: float=1.5
    confirmations: int=2
    tracks: dict=field(default_factory=dict)
    serial: int=0
    last_frame: float|None=None

    def __post_init__(self):
        if set(self.zones)!=set(POSITIONS):
            raise ValueError("Exactly OUTSIDE, BETWEEN, INSIDE polygons required")
        if not 0<self.max_distance<=.5 or not 0<self.max_gap<=10 or self.confirmations<2:
            raise ValueError("Invalid tracking parameters")
        for poly in self.zones.values():
            if len(poly)<3 or len(poly)>64 or any(len(p)!=2 or not all(math.isfinite(v) and 0<=v<=1 for v in p) for p in poly):
                raise ValueError("Invalid zone polygon")
    def observe(self,boxes,now):
        if not math.isfinite(now) or (self.last_frame is not None and now<=self.last_frame):
            raise ValueError("Frame times must increase")
        boxes=[validate_box(b) for b in boxes]
        if len(boxes)>100:
            raise ValueError("Too many detections in one frame")
        self.last_frame=now
        # A gap in observations may be an occlusion, not confirmed continuous motion.
        self.tracks={k:t for k,t in self.tracks.items() if now-t.last<=self.max_gap}
        candidates={k:[i for i,b in enumerate(boxes) if math.dist(center(t.box),center(b))<=self.max_distance]
                    for k,t in self.tracks.items()}
        inverse={i:[k for k,ids in candidates.items() if i in ids] for i in range(len(boxes))}
        active={}
        observations=[]
        for i,b in enumerate(boxes):
            keys=inverse[i]
            if len(keys)==1 and len(candidates[keys[0]])==1:
                key=keys[0]
                track=self.tracks[key]
            elif keys:
                # Crossing or closely spaced vehicles: discard association.
                continue
            else:
                self.serial+=1
                key=self.serial
                track=Track(b,now)
            track.box,track.last=b,now
            z=position(b,self.zones)
            if z=="UNKNOWN":
                track.journey.clear()
                track.stable_zone="UNKNOWN"
                track.pending_zone="UNKNOWN"
                track.votes=0
            else:
                if z==track.pending_zone:
                    track.votes+=1
                else:
                    track.pending_zone,track.votes=z,1
                if track.votes>=self.confirmations and z!=track.stable_zone:
                    track.stable_zone=z
                    track.journey.append(z)
                    track.journey=track.journey[-3:]
                    # Only observed full ordered three-zone sequences count.
                    if not track.reported and track.journey in (list(POSITIONS),list(reversed(POSITIONS))):
                        observations.append({"track":key,"direction":"ENTRY" if z=="INSIDE" else "EXIT","time":now,"verified_passage":False})
                        track.reported=True
            active[key]=track
        # Unseen tracks are dropped immediately; no inferred movement through occlusion.
        self.tracks=active
        return observations
