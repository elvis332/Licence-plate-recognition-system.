"""Detect growing decoder backlog using relative presentation timestamps.

A relative clock cannot establish absolute capture time or detect fixed initial
delay. Unsupported/frozen timestamps are reported as unverified, never zero lag.
"""
import math

class StreamClock:
    def __init__(self,limit=1.5,grace=2.0):
        self.limit=limit
        self.grace=grace
        self.origin=None
        self.best=None
        self.last_pts=None
        self.last_change=None
        self.lag=None
        self.state="UNVERIFIED"
        self.over_since=None

    def update(self,now,pts,fps):
        if not math.isfinite(pts) or not math.isfinite(fps) or fps<=0:
            self.state="UNVERIFIED"
            self.lag=None
            return False
        value=pts/fps
        if self.origin is None:
            self.origin=now
            self.best=now-value
            self.last_pts=value
            self.last_change=now
            return False
        if value<self.last_pts-.5:
            # Timestamp discontinuity: invalidate instead of accepting old frames.
            self.state="DISCONTINUITY"
            return True
        if value>self.last_pts:
            self.last_change=now
            self.last_pts=value
        elif now-self.last_change>2:
            self.state="UNVERIFIED"
            self.lag=None
            self.over_since=None
            return False
        offset=now-value
        self.best=min(self.best,offset)
        self.lag=max(0.,offset-self.best)
        if now-self.origin<self.grace or self.last_change==self.origin:
            return False
        self.state="RELATIVE_OK"
        if self.lag>self.limit:
            self.state="BACKLOG"
            if self.over_since is None:
                self.over_since=now
            return now-self.over_since>=.5
        self.over_since=None
        return False
