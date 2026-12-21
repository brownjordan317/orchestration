from math import dist
from time import monotonic

from ...gestures.combinations import Combinations
from ...gestures.open_palm import OpenPalm
from ...gestures.pinch import Pinch
from ...gestures.finger_sets import FingerSets
from ...gestures.finger_modifiers import FingerModifiers
from ...gestures.modifier_families import ModifierFamilies
from ...gestures.trackpad import Trackpad
from ...gestures.occlusion import Occlusion
from ...gestures.scroll import HeightScroll
from ...gestures.transform import Transform
from ...gestures.radial import RadialMenu
from .bindings import Bindings
from .motion import Motion


class Mouse:
    def __init__(self, bindings=None, clock=monotonic):
        self.clock = clock
        self.cursor_hand, self.bindings, swipes, self.comfort, rules, self.poses = Bindings.load(bindings, include_rules=True)
        self.families = ModifierFamilies(bindings or {}, clock)
        self.modifier_fingers = FingerModifiers.read(bindings or {})
        self.custom = Combinations(rules, self.comfort, clock, self.cursor_hand, swipes)
        self.pinch_hands = {"Left", "Right"} if rules else Bindings.pinch_hands(self.bindings)
        self.media = self.bindings.get("Left.pinky") == "wheel" and "pinky+pinky" not in self.bindings
        if self.families.mapping:
            self.pinch_hands.add("Right")
        if self.media:
            self.pinch_hands.add("Right")
        self.double_pinch = self.bindings.get("index+index") == "scroll"
        self.pad = Trackpad(swipes, clock=clock, comfort=self.comfort)
        self.gap = Occlusion(self.comfort.grace_ms, clock)
        self.scroller = HeightScroll(clock,kind=self.comfort.contact_type)
        self.reset()

    def reset_motion(self):
        self.motion = Motion(self.comfort, self.clock)

    def reset(self):
        self.custom.reset()
        self.families.reset()
        self.transform = self.wheel = None
        self.gap.clear()
        self.scroller.reset()
        self.scrolling = False
        self.holding = False
        self.press_after = 0
        self.pad.clear()
        self.hands = {}
        self.driver = None
        self.reset_motion()
        self.combo = ()
        self.frames = 0
        self.paired = False

    def held_pointer(self, spatial):
        """Steer from the cursor hand only, even when a shortcut uses both hands."""
        hand = spatial.get(self.cursor_hand)
        rule = self.custom.fired
        if hand is None or not rule or self.poses.move == "Disabled":
            return None
        finger = Combinations.PINCHES.get(rule[self.cursor_hand])
        if finger:
            return Pinch.point(hand, finger, self.comfort.contact_type)
        tip, _ = self.poses.resolve(self.pad.extended(hand), OpenPalm.matches(hand))
        return hand[tip][:2] if tip is not None else None

    def missing_input(self, points):
        if self.families.active:
            return "Right" not in points or (self.families.left and "Left" not in points)
        if self.wheel:
            return "Left" not in points or (self.wheel.control == "volume" and "Right" not in points)
        if self.custom.active:
            return self.custom.missing(points)
        if self.transform or self.scrolling:
            return not {"Left", "Right"}.issubset(points)
        if self.holding:
            return any(side not in points for side, _ in self.combo)
        return bool(self.pad.samples) and self.cursor_hand not in points

    def update(self, points):
        points = {s: p for s, p in points.items() if dist(p[5][:2], p[17][:2]) >= 20}
        missing = self.missing_input(points)
        self.gap.timeout = (self.custom.grace_ms if self.custom.active else self.comfort.grace_ms)/1000
        if self.gap.expired(missing):
            self.reset()
        elif missing:
            if self.families.active:
                self.reset_motion()
                family = self.families
                for side, expected in (("Left", family.left), ("Right", family.finger)):
                    if expected and side in points and self.hands[side].update(points[side]) != expected:
                        self.reset()
                        return {}
                if family.output and family.left:
                    return {"hold": self.action((("Left", family.left),))}
                return {}
            if self.custom.active:
                self.custom.suspend()
                for s, h in points.items():
                    expected = self.custom.PINCHES.get(self.custom.active[0 if s == "Left" else 1])
                    if expected and self.hands[s].update(h) != expected:
                        self.custom.key_hold = None
                        self.custom.done = True
                        self.custom.dragging = False
            if self.wheel:
                self.wheel.suspend()
                if self.wheel.control == "volume" and any(
                        self.hands[s].update(h) != "pinky" for s, h in points.items()):
                    self.wheel.control = "ending"
            if self.transform:
                self.transform.anchor = None
                if any(self.hands[s].update(h) != "middle" for s, h in points.items()):
                    self.transform.ending = True
            # Never replay motion or wheel ticks from a hidden hand.
            self.reset_motion()
            self.scroller.reset()
            if self.scrolling and any(self.hands[side].update(hand) != "index"
                                      for side, hand in points.items()):
                self.reset()
            if self.holding:
                return {"hold": self.action()}
            if self.custom.key_hold:
                return dict(Combinations.ACTIONS[self.custom.key_hold["Action"]])
            return {"hold": self.custom.held_button} if self.custom.dragging else {}
        if not points or any(side not in points for side, _ in self.combo):
            self.reset()
        if not points:
            return {}
        driver = self.cursor_hand if self.cursor_hand in points else next(iter(points))
        if driver != self.driver:
            self.driver = driver
            self.pad.clear()
            self.reset_motion()
        spatial = points
        points = {side: [p[:2] for p in hand] for side, hand in points.items()}
        self.hands = {side: hand for side, hand in self.hands.items() if side in points}
        palm = OpenPalm.matches(points[self.driver])
        for side in self.pinch_hands.intersection(points):
            if side not in self.hands:
                modifiers = self.modifier_fingers if side == "Left" else ()
                self.hands[side] = Pinch(self.comfort, self.clock, modifiers)
        stable = bool(self.families.left or self.holding or self.scrolling or self.transform or self.wheel
                      or self.custom.dragging or self.custom.frames >= 2)
        combo = tuple((side, finger) for side in sorted(self.hands)
                      if (finger := self.hands[side].update(spatial[side], stable=stable)))
        pinches = dict(combo)
        if self.families.mapping:
            event = self.families.update(self, spatial, pinches)
            if event is not None:
                return event
        if not (self.holding or self.scrolling or self.transform or self.wheel):
            event = self.custom.update(spatial, pinches)
            if event is not None:
                self.combo, self.frames, self.paired = (), 0, False
                self.pad.clear()
                if ("key_hold" in event or "hold" in event) and "pointer" not in event:
                    target = self.held_pointer(spatial)
                    if target is not None:
                        event["pointer"] = target
                if "pointer" in event:
                    event.update(self.motion.move(event.pop("pointer")))
                else:
                    self.reset_motion()
                if event.pop("wheel", False):
                    self.wheel = RadialMenu(self.clock, self.comfort)
                    self.wheel.trigger = pinches["Left"]
                    self.custom.reset()
                return event
        both_pinkies = self.media and pinches == {"Left": "pinky", "Right": "pinky"}
        if (not self.wheel and not self.holding and not self.scrolling and not self.combo
                and (both_pinkies or self.action(combo) == "wheel")):
            self.pad.clear()
            self.reset_motion()
            self.wheel = RadialMenu(self.clock, self.comfort)
        if self.wheel:
            if both_pinkies and self.wheel.control in (None, "volume"):
                return self.wheel.adjust_volume(points)
            if self.wheel.control in ("volume", "ending") and "pinky" in pinches.values():
                self.wheel.suspend()
                self.wheel.control = "ending"
                return {}
            if pinches == {"Left": self.wheel.trigger}:
                return self.wheel.update(spatial.get("Right"))
            if both_pinkies and self.wheel.control == "tracks":
                self.wheel.pad.clear()
                return {}
            # Keep the return stroke from triggering browser navigation.
            self.pad.cooldown = max(self.pad.cooldown, self.wheel.pad.cooldown)
            self.wheel = None
            return {}
        if not self.holding and not self.scrolling:
            if self.transform or self.action(combo) == "transform":
                if not self.transform:
                    self.transform = Transform(self.comfort.contact_type)
                    self.combo, self.frames, self.paired = (), 0, False
                    self.pad.clear()
                    self.reset_motion()
                if not self.transform.ending and self.action(combo) == "transform":
                    return self.transform.update(points)
                self.transform.ending = True
                if not combo:
                    self.transform = None
                return {}
        if self.double_pinch:
            both = pinches.get("Left") == pinches.get("Right") == "index"
            if self.scrolling or (both and not self.holding):
                self.combo = ()
                self.frames = 0
                self.paired = False
                self.pad.clear()
                self.reset_motion()
                self.scrolling = True
                if both:
                    return self.scroller.update(points) or {}
                # Stop at the first release. Consume the trailing pinch so it
                # cannot become a click, drag or swipe.
                self.scroller.reset()
                if "index" not in pinches.values():
                    self.scrolling = False
                return {}
            if pinches == {"Right": "index"} and not self.combo and "Right.index" not in self.bindings:
                self.pad.clear()
                self.reset_motion()
                return {}
        # Keep a preparatory right pinch from moving the cursor or starting a swipe.
        prepared = (pinches.get("Right") in self.custom.right_pinches or
                    (pinches.get("Right") == "middle" and self.bindings.get("middle+middle") == "transform"))
        if prepared and len(combo) == 1 and not self.combo and self.action(combo) is None:
            self.pad.clear()
            self.reset_motion()
            return {}
        if self.double_pinch or self.bindings.get("middle+middle") == "transform":
            if len(combo) < 2 or self.action(combo) is None or self.holding:
                combo = tuple(item for item in combo if self.action((item,)) in ("left", "right", "middle"))
        if self.holding:
            # Additional contacts cannot take ownership of an established drag.
            combo = tuple(item for item in self.combo if item in combo)
        cursor = spatial.get(self.cursor_hand)
        fingers = self.pad.classify(cursor) if cursor else ()
        if fingers == FingerSets.SWIPES[4] and not palm:
            # A spread thumb must never trigger a four-finger swipe.
            palm = dist(cursor[4][:2], cursor[5][:2]) > .55*dist(cursor[5][:2], cursor[17][:2])
        tip, lifted = self.poses.resolve(fingers, palm)
        if lifted:
            self.reset_motion()
        if palm or lifted or combo or self.combo:
            self.pad.clear()
        if self.combo and any(side not in points or self.hands[side].cancelled for side, _ in self.combo):
            self.holding = False
            self.combo = ()
            self.frames = 0
            self.paired = False
            self.reset_motion()
            return {}
        if lifted and not combo and (not self.combo or self.frames < 2):
            self.combo = ()
            self.frames = 0
            self.paired = False
            return {"lifted": True}
        if combo:
            if self.paired and len(combo) == 1:
                self.reset_motion()
                return {}
            if combo != self.combo:
                self.holding = False
                self.press_after = self.scroller.clock() + .15
                self.frames = 0
                self.reset_motion()
            self.combo = combo
            self.frames += 1
            self.paired |= len(combo) == 2
            button = self.action()
            if self.frames >= 2 and button in ("left", "middle"):
                wait = button == "middle" or (self.double_pinch and len(points) == 2)
                if wait and not self.holding and self.scroller.clock() < self.press_after:
                    return {}
                self.holding = True
                event = {"hold": button}
                if cursor and tip is not None:
                    event.update(self.motion.move(cursor[tip][:2]))
                else:
                    self.reset_motion()
                return event
            return {}
        if self.combo:
            action = self.action()
            was_held = self.holding
            self.holding = False
            self.combo = ()
            self.paired = False
            self.frames, frames = 0, self.frames
            self.reset_motion()
            if frames >= 2 and not was_held and action in ("left", "right", "middle"):
                return {"click": action}
            return {}
        if self.cursor_hand not in points:
            return {}
        if palm or (len(fingers) == 1 and tip is None):
            self.pad.clear()
            event = {}
        else:
            event = self.pad.update(cursor, fingers)
        if tip is not None:
            return self.motion.move(points[self.cursor_hand][tip])
        self.reset_motion()
        return event

    @property
    def feedback(self):
        if self.gap.since is not None:
            return "TRACKING GAP"
        if self.wheel:
            if self.wheel.control == "ending":
                return "RELEASE BOTH"
            if self.wheel.control == "volume":
                return "MEDIA WHEEL " + (self.wheel.selection or "paused").upper()
            return "MEDIA WHEEL " + (self.wheel.selection or "Right 2 fingers: tracks").upper()
        if self.transform:
            return "RELEASE BOTH" if self.transform.ending else (self.transform.kind or "Zoom or rotate").upper()
        if self.custom.active:
            return self.custom.feedback
        if self.scroller.rate:
            direction = "UP" if self.scroller.rate > 0 else "DOWN"
            return f"SCROLL {direction} {abs(self.scroller.rate):.1f}/s"
        if self.scrolling:
            return "SCROLL PAUSED"
        if self.families.feedback:
            return self.families.feedback
        if self.combo:
            if self.holding:
                return self.action().upper() + " HELD"
            return "PINCH " + "+".join(finger.upper() for _, finger in self.combo)
        if len(self.pad.fingers) in (2, 3, 4):
            return " + ".join(FingerSets.NAMES[i].upper() for i in self.pad.fingers)
        return None

    def action(self, combo=None):
        combo = self.combo if combo is None else combo
        key = "+".join(f"{side}.{finger}" for side, finger in combo)
        fallback = "+".join(finger for _, finger in combo)
        return self.bindings.get(key, self.bindings.get(fallback))
