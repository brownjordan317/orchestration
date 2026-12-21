from collections import deque
from math import hypot
from statistics import median
from time import monotonic


class Metrics:
    """Rolling measurements from camera delivery to command dispatch."""

    def __init__(self):
        self.frames = deque(maxlen=240)
        self.interruption = None
        self.recovery = None
        self.jitter = deque(maxlen=120)

    def add(self, captured, inference, event, occluded, finished=None):
        now = monotonic() if finished is None else finished
        self.frames.append((now, inference, (now-captured)*1000))
        if occluded and self.interruption is None:
            self.interruption = now
        elif not occluded and self.interruption is not None:
            self.recovery = round((now-self.interruption)*1000)
            self.interruption = None
        self.jitter.append(hypot(*event.get("move", (0, 0))))

    def summary(self):
        if not self.frames:
            return {}
        t, inference, latency = zip(*self.frames)
        return {"fps": round((len(t)-1)/max(.001, t[-1]-t[0]), 1),
                "inference_ms": round(median(inference), 1),
                "dispatch_ms": round(median(latency), 1),
                "p95_ms": round(sorted(latency)[int(.95*(len(t)-1))], 1),
                "gap_ms": self.recovery, "rms_move_px": round((sum(v*v for v in self.jitter)/len(self.jitter))**.5, 2)}
