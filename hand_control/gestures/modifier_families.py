from math import dist

from ..actions.modifiers import ClickModifiers
from .pinch import Pinch


class ModifierFamilies:
    """One steering pinch modifies any ordinary left-hand mouse button."""

    FIELD = "Right pinch modifiers"
    STICKY = "Sticky modifiers"
    PRESET = {"ring": "shift", "pinky": "ctrl"}
    LABELS = {"ctrl":"Control", "shift":"Shift", "alt":"Alt / Option", "cmd":"Command / Super"}
    BUTTONS = ("left", "middle", "right")

    @classmethod
    def validate(cls, mapping, sticky, bindings, rules):
        if type(sticky) is not bool or not isinstance(mapping, dict):
            raise ValueError("Invalid right pinch modifier settings.")
        for finger, key in mapping.items():
            if finger not in Pinch.TIPS or key not in ClickModifiers.KEYS:
                raise ValueError("Choose a supported right pinch and modifier.")
            pose = finger.capitalize() + " pinch"
            conflict = bindings.get("Right."+finger, bindings.get(finger))
            for name, action in bindings.items():
                if action and name.endswith("+"+finger):
                    conflict = {"transform":"Zoom and rotate", "scroll":"Scroll"}.get(action, action)
            for rule in rules:
                if rule["Right"] == pose:
                    conflict = rule["Action"]
            if conflict:
                raise ValueError(f"Right {finger} pinch is already used by {conflict}. Choose another modifier finger.")

    def __init__(self, config, clock):
        self.mapping = config.get(self.FIELD, {})
        self.sticky = config.get(self.STICKY, False)
        self.clock = clock
        self.reset()

    def reset(self):
        self.finger = self.left = self.pending = self.output = self.latched = None
        self.button = None
        self.frames = self.samples = 0
        self.used = False
        self.expiry = 0

    @property
    def active(self):
        return self.finger is not None

    @property
    def feedback(self):
        if self.active:
            key = self.LABELS[self.mapping[self.finger]]
            if self.left:
                phase = "forming" if self.frames < 2 else ("release to click" if self.button == "right" else "held")
                return f"{key} + {self.button} button · {phase}"
            return key + (" · ready to steer" if self.samples >= 2 else " · forming")
        if self.latched:
            return self.LABELS[self.latched] + " · held"
        if self.pending and self.clock() < self.expiry:
            return self.LABELS[self.pending] + " · next click"
        return None

    def apply(self, event, mode):
        if self.pending and (self.clock() >= self.expiry or mode.scrolling or mode.wheel
                             or mode.transform or mode.custom.active):
            self.pending = None
        if "hold" not in event:
            self.latched = None
        if "click" not in event and "hold" not in event:
            return
        key = self.output or self.latched
        if not key and self.pending and not mode.custom.active:
            key, self.pending = self.pending, None
            if "hold" in event:
                self.latched = key
        if key:
            event["modifiers"] = list(dict.fromkeys((*event.get("modifiers", ()), key)))

    def update(self, mode, spatial, pinches):
        self.output = None
        right, left = pinches.get("Right"), pinches.get("Left")
        if mode.media and right == left == "pinky" and not self.left:
            self.reset()
            return None
        if not self.active:
            if (right not in self.mapping or mode.holding or mode.scrolling or mode.wheel
                    or mode.transform or mode.custom.active or mode.paired):
                return None
            if left and mode.action((("Left", left),)) not in self.BUTTONS:
                return None
            self.finger = right
            self.origin = Pinch.point(spatial["Right"], right, mode.comfort.contact_type)
            self.samples = 0
            self.used = False
            mode.pad.clear()
            mode.reset_motion()
            mode.combo, mode.frames = (), 0
        if right != self.finger:
            if (self.sticky and not self.used and self.samples >= 2 and "Right" in spatial
                    and not right and not mode.hands["Right"].cancelled and not left):
                key = self.mapping[self.finger]
                self.pending = None if key == self.pending else key
                self.expiry = self.clock() + 5
            if (self.left and self.frames >= 2 and not left
                    and mode.action((("Left", self.left),)) == "right"
                    and not mode.hands["Left"].cancelled):
                self.output = self.mapping[self.finger]
            self.finger = self.left = None
            self.frames = 0
            mode.reset_motion()
            # Consume a trailing pinch so releasing the steering hand cannot click.
            if left:
                mode.hands["Left"].finger = None
                mode.hands["Left"].armed = False
            return {"click": "right"} if self.output else {}
        self.samples += 1
        target = Pinch.point(spatial["Right"], right, mode.comfort.contact_type)
        hand = spatial["Right"]
        if dist(target, self.origin) > .35 * max(dist(hand[5], hand[17]), dist(hand[0], hand[9])):
            self.used = True
        event = mode.motion.move(target) if mode.poses.move != "Disabled" else {}
        if self.left and left != self.left:
            button = mode.action((("Left", self.left),))
            self.left = None
            if button == "right" and self.frames >= 2 and not mode.hands["Left"].cancelled:
                self.output = self.mapping[right]
                return {"click": "right"}
            return {}
        if left:
            button = mode.action((("Left", left),))
            if button in self.BUTTONS:
                if not self.left:
                    self.frames = 0
                self.left = left
                self.button = button
                self.used = True
                self.pending = None
                self.frames += 1
                if self.frames >= 2 and button != "right":
                    self.output = self.mapping[right]
                    event["hold"] = button
        return event
