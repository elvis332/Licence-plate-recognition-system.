"""Temporal confirmation of plate observations, independent of camera hardware."""
from dataclasses import dataclass, field
from .recognition import PlateMatch

@dataclass
class ObservationTracker:
    min_confidence: float = .80
    required_frames: int = 2
    max_gap: float = 12.
    cooldown: float = 60.
    previous: dict = field(default_factory=dict)
    logged: dict = field(default_factory=dict)

    def reset(self):
        self.previous.clear()

    def observe(self, matches: list[PlateMatch], now: float) -> list[PlateMatch]:
        # One vote per plate per successfully processed frame.
        best = {}
        for match in matches:
            if self.min_confidence <= match.confidence <= 1.0:
                if match.plate not in best or match.confidence > best[match.plate].confidence:
                    best[match.plate] = match
        current = {}
        confirmed = []
        for plate, match in best.items():
            score = match.confidence
            count, last, min_score = self.previous.get(plate, (0, -1e10, 1.))
            if now - last > self.max_gap:
                count, min_score = 0, 1.
            count += 1
            min_score = min(min_score, score)
            current[plate] = (count, now, min_score)
            if count >= self.required_frames and now - self.logged.get(plate, -1e10) >= self.cooldown:
                confirmed.append(PlateMatch(plate, min_score, match.evidence_jpeg))
        self.previous = current
        self.logged = {plate: stamp for plate, stamp in self.logged.items()
                       if now - stamp < self.cooldown}
        return confirmed

    def mark_logged(self, plate: str, now: float):
        self.logged[plate] = now
