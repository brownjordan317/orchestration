from math import atan2, degrees, hypot

from .pinch import Pinch


class Transform:
    """Lock the first deliberate movement until both middle pinches end."""

    def __init__(self, contact="Thumb to tip"):
        self.contact = contact
        self.kind = None
        self.anchor = None
        self.ending = False

    def update(self, hands):
        left, right = (Pinch.point(hands[side], "middle",self.contact) for side in ("Left", "Right"))
        dx, dy = right[0]-left[0], right[1]-left[1]
        span, angle = hypot(dx, dy), degrees(atan2(dy, dx))
        if span < 70:
            self.anchor = None
            return {}
        if self.anchor is None:
            self.anchor = span, angle
            return {}
        initial, start = self.anchor
        spread = (span-initial)/max(42, initial*.18)
        twist = ((angle-start+180) % 360-180)/24
        if not self.kind:
            if max(abs(spread), abs(twist)) < 1:
                return {}
            self.kind = "Zoom" if abs(spread) >= abs(twist) else "Rotate"
        amount = spread if self.kind == "Zoom" else twist
        if abs(amount) < 1:
            return {}
        self.anchor = span, angle
        if self.kind == "Zoom":
            return {"shortcut": "zoom in" if amount > 0 else "zoom out"}
        return {"shortcut": "rotate right" if amount > 0 else "rotate left"}
