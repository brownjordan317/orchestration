from math import copysign, trunc
from time import monotonic

from .pinch import Pinch


class HeightScroll:
    """Convert vertical pinch separation at 640px frame width to wheel ticks per second."""

    def __init__(self, clock=monotonic, maximum=36, sensitivity=.20, *, finger="index", kind="Thumb to tip"):
        self.kind = kind
        self.finger = finger
        self.maximum = maximum
        self.sensitivity = sensitivity
        self.clock = clock
        self.reset()

    def reset(self):
        self.last = None
        self.rate = 0
        self.remainder = 0.0

    def update(self, hands):
        if "Left" not in hands or "Right" not in hands:
            self.reset()
            return None
        # Image y increases downward. Positive wheel ticks scroll up.
        gap = Pinch.point(hands["Left"], self.finger,self.kind)[1] - Pinch.point(hands["Right"], self.finger,self.kind)[1]
        return self.from_gap(gap)

    def from_gap(self, gap):
        if abs(gap) <= 24:
            self.reset()
            return None
        now = self.clock()
        if self.rate * gap < 0:
            self.reset()
        self.rate = copysign(min(self.maximum, (abs(gap)-24)*self.sensitivity), gap)
        elapsed = 0 if self.last is None else min(now-self.last, .1)
        self.last = now
        self.remainder += self.rate * elapsed
        ticks = trunc(self.remainder)
        self.remainder -= ticks
        return {"scroll": ticks} if ticks else {}
