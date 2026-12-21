from collections import deque
from math import dist
from time import monotonic

from .finger_sets import FingerSets
from .comfort import Comfort


class Trackpad:
    """Classify extended fingers and measure strokes in mirrored screen coordinates."""

    def __init__(self, actions, clock=monotonic, comfort=Comfort()):
        self.comfort = comfort
        self.actions = actions
        self.clock = clock
        self.last_swipe = None
        self.cooldown = 0
        self.samples = deque()
        self.clear()

    def clear(self):
        self.samples.clear()
        self.fingers = ()
        self.dropouts = 0

    def extended(self, hand):
        size = max(dist(hand[0], hand[9]), dist(hand[5], hand[17]))
        result = [4] if FingerSets.thumb_out(hand) else []
        for i in (8, 12, 16, 20):
            if i in self.comfort.ignored:
                continue
            threshold = self.comfort.extension
            if i in self.fingers:
                threshold -= self.comfort.hysteresis
            reach = dist(hand[0], hand[i]) - dist(hand[0], hand[i-2])
            straight = dist(hand[i-3], hand[i]) - dist(hand[i-3], hand[i-2])
            if min(reach, straight) > threshold*size:
                result.append(i)
        return tuple(result)

    def classify(self, hand):
        fingers = self.extended(hand)
        # Ignore brief finger dropouts during a three- or four-finger swipe.
        if len(self.fingers) in (3, 4) and len(fingers) == len(self.fingers)-1 and self.dropouts < 2 and set(fingers) < set(self.fingers):
            self.dropouts += 1
            return self.fingers
        self.dropouts = 0
        return fingers

    def update(self, hand, fingers=None):
        if fingers is None:
            fingers = self.classify(hand)
        if self.dropouts:
            return {}  # Ignore unreliable fingertip positions during a dropout.
        if fingers != self.fingers:
            self.clear()
            self.fingers = fingers
        count = len(fingers)
        if fingers != FingerSets.SWIPES.get(count):
            return {}
        now = self.clock()
        # Weight the wrist most, with knuckles stabilizing the measured stroke.
        x, y = (.7*hand[0][axis] + .1*sum(hand[i][axis] for i in (5, 9, 13))
                for axis in (0, 1))
        if now < self.cooldown:
            return {}
        window = .52 if count >= 3 else .36
        while self.samples and now-self.samples[0][0] > window:
            self.samples.popleft()
        self.samples.append((now, x, y, dist(hand[0], hand[9])))
        start, ox, oy, palm = self.samples[0]
        dx, dy = x-ox, y-oy
        if len(self.samples) < 3 or now-start < .045:
            return {}
        threshold = max(self.comfort.min_swipe, self.comfort.swipe * palm)
        ratio = 1.2 if count == 3 else 1.5
        if abs(dx) >= threshold and abs(dx) >= ratio*abs(dy):
            direction = "left" if dx < 0 else "right"
        elif count >= 3 and abs(dy) >= threshold and abs(dy) >= ratio*abs(dx):
            direction = "up" if dy < 0 else "down"
        else:
            return {}
        action = self.actions.get(f"{count} fingers {direction}")
        if not action:
            return {}
        self.samples.clear()
        self.last_swipe = (f"{count} fingers {direction}", now)
        self.cooldown = now + .65
        return dict(action)
