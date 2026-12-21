from math import dist
from time import monotonic

from ...gestures.comfort import Comfort
from ...tracking.filtering.cursor import CursorFilter


class Motion:
    def __init__(self, comfort=Comfort(), clock=monotonic):
        self.comfort = comfort
        self.clock = clock
        self.anchor = None
        self.previous = None
        self.last = None
        self.speed = 0
        self.steady = None

    def move(self, tip):
        now = self.clock()
        if self.comfort.noise:
            if self.steady is not None and dist(self.steady, tip) <= self.comfort.noise:
                return {}
            self.steady = tip
        if self.anchor is None or dist(tip, self.anchor) > 120 or now-self.last > .25:
            self.filter = CursorFilter(self.comfort)
            self.anchor = self.previous = self.filter.apply(tip, 0, 0)
            self.last = now
            self.speed = 0
            return {}
        dt = max(now-self.last, 1/120)
        velocity = dist(tip, self.previous)/dt
        self.previous, self.last = tip, now
        self.speed += min(1, dt/.03)*(velocity-self.speed)
        tip = self.filter.apply(tip, self.speed, dt)
        if dist(tip, self.anchor) < 1.5:
            return {}
        # Apply acceleration after smoothing so gain cannot overshoot the camera anchor.
        fraction = min(1, max(0, (self.speed-65)/500))
        gain = self.comfort.precision + fraction*(self.comfort.speed-self.comfort.precision)
        dx, dy = ((v-a)*(.6+.3*fraction) for v, a in zip(tip, self.anchor))
        self.anchor = (self.anchor[0]+dx, self.anchor[1]+dy)
        return {"move": [dx*gain, dy*gain]}
