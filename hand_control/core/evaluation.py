from math import hypot
from statistics import median


class Evaluation:
    """Compute outcome metrics only where the operator supplied ground truth."""

    def __init__(self):
        self.idle_seconds = self.false_starts = 0
        self.matches = self.labeled = 0
        self.last_time = None
        self.last_action = self.last_label = None
        self.steps = []
        self.errors = []
        self.recovery = []
        self.lost = None

    @staticmethod
    def action(event):
        for k in ("click", "hold", "navigate", "window", "shortcut", "mac", "scroll", "move"):
            if k in event:
                value = event[k]
                if k == "move":
                    return "move"
                if k == "scroll":
                    value = "up" if value > 0 else "down"
                return f"{k}:{value}"
        return "idle"

    def add(self, frame, now, event, state, gain, expected):
        action = self.action(event)
        if state == "Occluded":
            if self.lost is None:
                self.lost = now
        elif self.lost is not None:
            if state not in ("Idle", "Lifted"):
                self.recovery.append((now-self.lost)*1000)
            self.lost = None
        if expected == "stationary":
            x, y = event.get("move", (0, 0))
            self.steps.append(hypot(round(x*gain), round(y*gain)))
        elif expected is not None:
            self.labeled += 1
            match = expected == action or expected == state
            self.matches += int(match)
            if not match:
                self.errors.append(frame)
            if expected == "idle":
                if self.last_label == "idle":
                    self.idle_seconds += min(.4, max(0, now-self.last_time))
                if action != "idle" and (action != self.last_action or self.last_label != "idle"):
                    self.false_starts += 1
        self.last_time, self.last_label, self.last_action = now, expected, action

    def result(self):
        return {
            "labeled_frames": self.labeled,
            "accuracy": self.matches/self.labeled if self.labeled else None,
            "mismatched_frames": self.errors,
            "idle_seconds": round(self.idle_seconds, 3),
            "unintended_action_starts": self.false_starts if self.idle_seconds else None,
            "unintended_per_hour": round(self.false_starts*3600/self.idle_seconds, 2) if self.idle_seconds else None,
            "stationary_rms_step_px": round((sum(x*x for x in self.steps)/len(self.steps))**.5, 2) if self.steps else None,
            "median_recovery_ms": round(median(self.recovery), 1) if self.recovery else None
        }
