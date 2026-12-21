from math import atan2, degrees, dist, hypot, isfinite
from time import monotonic

from .finger_sets import FingerSets
from .behavior import Behavior
from .open_palm import OpenPalm
from .scroll import HeightScroll
from .pinch import Pinch
from .trackpad import Trackpad
from ..actions.shortcuts import Shortcuts
from ..actions.modifiers import ClickModifiers


class Combinations:
    """Match configured poses and route their motion to a single action."""

    PINCHES = {f"{name.capitalize()} pinch": name for name in ("index", "middle", "ring", "pinky")}
    POSES = ("", *PINCHES, "One finger", *FingerSets.TIPS)
    SWIPES = ("Swipe left", "Swipe right", "Swipe up", "Swipe down")
    MOTIONS = ("Pull apart", "Bring together", "Right higher", "Right lower",
               "Turn clockwise", "Turn counterclockwise", "No movement", *SWIPES)
    ACTIONS = {key.capitalize(): {"shortcut": key} for key in Shortcuts.COMMANDS}
    ACTIONS.update({name: {"key_hold": key} for name, key in ClickModifiers.HOLDS.items()})
    ACTIONS.update({name.capitalize()+" click": {"click": name} for name in ("left", "right", "middle")})

    ACTIONS.update({"Move pointer":{"pointer":True}, "Reposition":{"lifted":True},
                    "Drag":{"hold":"left", "pointer":True}, "Media wheel":{"wheel":True},
                    "Scroll up":{"scroll":1}, "Scroll down":{"scroll":-1},
                    "Previous window":{"window":"previous"}, "Next window":{"window":"next"},
                    "Previous Space":{"mac":"left"}, "Next Space":{"mac":"right"},
                    "App Exposé":{"mac":"down"}, "Mission Control":{"mac":"up"}})

    @classmethod
    def variants(cls, pose):
        return ("Point", "Middle only", "Ring only", "Pinky only") if pose == "One finger" else (pose,)

    @classmethod
    def validate(cls, rules, bindings, pointer=None, side="Right", swipes=None):
        if not isinstance(rules, list):
            raise ValueError("Gestures must be a list.")
        seen = {}
        for r in rules:
            Behavior.validate(r)
            pair = r["Left"], r["Right"]
            if any(p not in cls.POSES for p in pair) or r["Motion"] not in cls.MOTIONS:
                raise ValueError("Unknown hand pose or motion.")
            if not isinstance(r["Action"], str) or r["Action"] not in cls.ACTIONS:
                raise ValueError("Choose an available gesture action.")
            turn = r["Motion"].startswith("Turn")
            low, high = (10, 120) if turn else (.25, 3)
            n = r["Threshold"]
            if type(n) not in (int, float) or not isfinite(n) or not low <= n <= high:
                raise ValueError(f"Threshold must be between {low} and {high}.")
            left, right = (cls.PINCHES.get(p) for p in pair)
            motion = r["Motion"]
            if r["Action"] in ClickModifiers.HOLDS and (
                    motion != "No movement" or r.get("Activation", "Automatic") != "Automatic"):
                raise ValueError("Choose No movement and Automatic to hold a key until the pose ends.")
            if r["Action"] in ("Move pointer", "Drag", "Media wheel") and motion != "No movement":
                raise ValueError("Choose No movement to keep this action active while holding the pose.")
            if not any(pair):
                raise ValueError("Choose a pose for at least one hand.")
            if not all(pair) and motion not in (*cls.SWIPES, "No movement"):
                raise ValueError("Add the other hand for relative movement.")
            if r["Action"] == "Media wheel" and not left:
                raise ValueError("Choose a left pinch to operate the media wheel.")
            if left == "pinky" and bindings.get("Left.pinky") == "wheel":
                raise ValueError("Left pinky opens the media wheel. Choose another pose or disable the wheel.")
            if left and right and bindings.get(left+"+"+right):
                raise ValueError("This pinch pair already has a binding. Disable it first or change a pose.")
            if left and not right and bindings.get("Left."+left, bindings.get(left)) == "left":
                raise ValueError("This combination would interrupt click and drag. Choose another left pose.")
            if not all(pair):
                hand, pose = ("Left", pair[0]) if pair[0] else ("Right", pair[1])
                finger = cls.PINCHES.get(pose)
                if finger and bindings.get(hand+"."+finger, bindings.get(finger)):
                    raise ValueError(f"{hand} {pose.lower()} already has a binding.")
                if hand == side and pointer:
                    for name, other in (("Move pointer", pointer.move), ("Reposition", pointer.lift)):
                        other = "Point" if other == "Index only" else other
                        if set(cls.variants(pose)) & set(cls.variants(other)):
                            raise ValueError(f"{name} already uses this pose.")
                count = next((n for n, tips in FingerSets.SWIPES.items() if FingerSets.POSES[tips] == pose), None)
                if hand == side and count and swipes:
                    for direction in cls.SWIPES:
                        key = f"{count} fingers {direction.split()[-1]}"
                        if swipes.get(key) and motion in (direction, "No movement"):
                            raise ValueError(f"{FingerSets.swipe_label(key)} already has a binding.")
            for a in cls.variants(pair[0]):
                for b in cls.variants(pair[1]):
                    motions = seen.setdefault((a, b), {})
                    conflict = motions.get(motion) or motions.get("No movement")
                    if motion == "No movement" and motions:
                        conflict = next(iter(motions.values()))
                    if conflict:
                        raise ValueError(f"{conflict} already uses this combination. Change a pose or movement.")
                    motions[motion] = r["Action"]

    def __init__(self, rules, comfort, clock=monotonic, side="Right", swipes=None):
        self.clock, self.side = clock, side
        self.comfort = comfort
        self.rate = HeightScroll(clock)
        self.fired = None
        self.rules = {}
        self.right_pinches = set()
        for r in rules:
            self.rules.setdefault((r["Left"], r["Right"]), []).append(r)
            if r["Right"] in self.PINCHES:
                self.right_pinches.add(self.PINCHES[r["Right"]])
        for group in self.rules.values():
            group.sort(key=lambda r:-r.get("Priority",50))
        self.pad = Trackpad(swipes or {}, clock, comfort)
        self.reset()

    def reset(self):
        self.pad.clear()
        self.active = self.anchor = None
        self.feedback = None
        self.done = False
        self.frames = 0
        self.rate.reset()
        self.dragging = False
        self.key_hold = None
        self.held_rule = None
        self.pose_gap = None
        self.cooldown = 0
        self.pending = None
        self.repeat_at = 0
        self.started = None
        self.armed = {}
        self.grace_ms = self.comfort.grace_ms

    def suspend(self):
        self.pad.clear()
        # Keep the original release boundary for movement-triggered holds.
        if not self.held_rule:
            self.anchor = None
        self.frames = 0
        self.rate.reset()
        self.started = None

    def pose(self, hand, pinch):
        if pinch:
            return pinch.capitalize()+" pinch"
        if OpenPalm.matches(hand):
            return "Open palm"
        fingers = self.pad.extended(hand)
        return FingerSets.POSES.get(fingers)

    @classmethod
    def reference(cls, hand, pose, kind="Thumb to tip"):
        if pose in cls.PINCHES:
            return Pinch.point(hand, cls.PINCHES[pose], kind)
        indices = (5, 9, 13, 17) if pose == "Open palm" else FingerSets.TIPS[pose]
        return tuple(sum(hand[i][axis] for i in indices)/len(indices) for axis in (0, 1))

    @property
    def held_button(self):
        return "middle" if self.held_rule and self.held_rule["Action"] == "Middle click" else "left"

    def partial_pose(self, poses):
        for expected, actual in zip(self.active, poses):
            if not expected or actual in self.variants(expected):
                continue
            tips = set(FingerSets.TIPS.get(expected, ()))
            visible = set(FingerSets.TIPS.get(actual, ()))
            if (not tips or actual in self.PINCHES or not visible < tips
                    or len(tips - visible) != 1):
                return False
        return True

    def missing(self, hands):
        return self.active and any(p and s not in hands for s,p in zip(("Left","Right"), self.active))

    def update(self, hands, pinches):
        self.fired = None
        if not self.rules:
            return None
        sides = ("Left", "Right")
        poses = tuple(self.pose(hands[s], pinches.get(s)) if s in hands else None for s in sides)
        now = self.clock()
        for side,pose in zip(sides,poses):
            if pose:
                self.armed[side,pose] = now
        def ready(pair, rule):
            first = rule.get("First pose","None")
            driver = self.side if pair[sides.index(self.side)] else next(s for s,p in zip(sides,pair) if p)
            return first == "None" or self.active == pair or (poses[sides.index(driver)] != first and
                now-self.armed.get((driver,first),-10) <= 1.5)
        matches = [pair for pair in self.rules if all(not p or actual in self.variants(p)
                      for p, actual in zip(pair, poses)) and any(ready(pair,r) for r in self.rules[pair])]
        if self.active and self.active not in matches:
            # A partially hidden raised finger can flicker during a hold. Freeze
            # motion briefly, but never substitute another finger or a lost pinch.
            if self.dragging and self.partial_pose(poses):
                if self.pose_gap is None:
                    self.pose_gap = now
                if now - self.pose_gap < min(.09, self.grace_ms / 1000):
                    return {"hold": self.held_button}
            # A right pinch can be shared by several click chords. Re-arm on
            # left release, but still consume a trailing left pinch on right release.
            if (self.dragging and self.active[0] in self.PINCHES
                    and self.active[1] in self.PINCHES and "Left" not in pinches
                    and poses[1] == self.active[1] and self.held_rule
                    and self.held_rule["Action"] in ("Left click", "Middle click")
                    and self.held_rule["Motion"] == "No movement"):
                self.reset()
                return {}
            if any(p in self.PINCHES and s in pinches for s,p in zip(sides,self.active)):
                self.done = True
                self.key_hold = None
                self.dragging = False
                self.feedback = "RELEASE PINCHES"
            else:
                self.reset()
            return {}
        self.pose_gap = None
        if not matches:
            return None
        pair = self.active or max(matches, key=lambda p: (self.rules[p][0].get("Priority",50),sum(bool(v) for v in p)))
        if not self.active:
            self.candidates = [r for r in self.rules[pair] if ready(pair,r)]
            grace = self.candidates[0].get("Grace ms",-1)
            self.grace_ms = self.comfort.grace_ms if grace < 0 else grace
        self.active = pair
        if self.done:
            return {}
        if self.clock() < self.cooldown:
            return {}
        self.frames += 1
        refs = {side:self.reference(hands[side], pose, self.comfort.contact_type) for side, pose, required in zip(sides, poses, pair)
                if required}
        driver = self.side if self.side in refs else next(iter(refs))
        a, b = refs.get("Left", refs[driver]), refs.get("Right", refs[driver])
        dx, dy = b[0]-a[0], b[1]-a[1]
        span, angle = hypot(dx, dy), degrees(atan2(dy, dx))
        wrist = hands[driver][0]
        if self.anchor is None:
            palm = sum(max(dist(hands[s][5], hands[s][17]), dist(hands[s][0], hands[s][9]))
                       for s in refs)/len(refs)
            self.anchor = span, angle, max(20, palm), wrist, self.clock()
            self.original = {s:[tuple(pt[:2]) for pt in hands[s]] for s in refs}
            self.initial_refs = dict(refs)
        start, rotation, scale, origin, started = self.anchor
        twist = (angle-rotation+180) % 360-180 if min(start, span) >= scale else 0
        sx, sy = wrist[0]-origin[0], wrist[1]-origin[1]
        values = {"Pull apart": (span-start)/scale, "Bring together": (start-span)/scale,
                  "Right higher": -dy/scale, "Right lower": dy/scale,
                  "Turn clockwise": twist, "Turn counterclockwise": -twist, "No movement": 3,
                  "Swipe left": -sx/scale, "Swipe right": sx/scale,
                  "Swipe up": -sy/scale, "Swipe down": sy/scale}
        options = self.candidates
        self.feedback = " / ".join(r["Motion"] for r in options).upper()
        if not self.dragging and len(refs) == 1 and driver == self.side and any(r["Motion"] in self.SWIPES for r in options):
            # A changed swipe owns its direction only. Preserve the other native directions.
            fallback = self.pad.update(hands[driver])
            if fallback:
                self.suspend()
                self.cooldown = self.clock()+.65
                return fallback
        if self.key_hold:
            self.fired = self.key_hold
            self.feedback = self.key_hold["Action"].upper()
            return dict(self.ACTIONS[self.key_hold["Action"]])
        if self.held_rule and self.held_rule.get("Release", "Release pose") == "Release pose":
            self.fired = self.held_rule
            return {"hold": self.held_button}
        if self.frames < 2:
            return {"hold": self.held_button} if self.dragging else {}
        for r in options:
            motion, action = r["Motion"], r["Action"]
            activation = r.get("Activation","Automatic")
            ref = r.get("Reference","Automatic")
            amount, primary, lateral = values[motion], sx, sy
            target = refs[driver]
            if ref != "Automatic":
                curr = {s:Behavior.reference(hands[s],ref,refs[s]) for s in refs}
                base = {s:Behavior.reference(self.original[s],ref,self.initial_refs[s]) for s in refs}
                target = curr[driver]
                primary,lateral = target[0]-base[driver][0],target[1]-base[driver][1]
                if motion in self.SWIPES:
                    amount = (-primary,primary,-lateral,lateral)[self.SWIPES.index(motion)]/scale
                elif len(curr) == 2 and motion != "No movement":
                    def geometry(points):
                        x,y = (points["Right"][i]-points["Left"][i] for i in (0,1))
                        return hypot(x,y),degrees(atan2(y,x)),y
                    d,t,h = geometry(curr)
                    d0,t0,_ = geometry(base)
                    delta = (t-t0+180)%360-180
                    amount = {"Pull apart":(d-d0)/scale,"Bring together":(d0-d)/scale,
                              "Right higher":-h/scale,"Right lower":h/scale,
                              "Turn clockwise":delta,"Turn counterclockwise":-delta}[motion]
            if self.pending is not None and self.pending is not r:
                continue
            if self.pending is r and amount <= r["Threshold"]*r.get("Release percent",45)/100:
                self.pending = self.started = self.held_rule = None
                self.dragging = False
                self.rate.reset()
                return {}
            if amount < r["Threshold"] and self.pending is None:
                continue
            if motion in self.SWIPES and self.pending is not r:
                main, cross = (primary,lateral) if motion in self.SWIPES[:2] else (lateral,primary)
                if abs(main) < max(self.comfort.min_swipe, 1.2*abs(cross)) or self.clock()-started < .045:
                    continue
            event = dict(self.ACTIONS[action])
            if self.started is None:
                self.started = now
            if not self.dragging and now-self.started < r.get("Hold ms",0)/1000:
                return {}
            self.fired = r
            if "key_hold" in event:
                self.key_hold = r
                self.feedback = action.upper()
                return event
            if activation == "Hold" or (activation == "Automatic" and motion == "No movement"
                                        and action in ("Left click", "Middle click")):
                self.held_rule = r
                if r.get("Release") == "Return to start":
                    self.pending = r
                self.dragging = True
                return {"hold": self.held_button}
            if activation in ("Repeat","Continuous"):
                self.pending = r
                if now < self.repeat_at:
                    return {}
                period = r.get("Repeat ms",450)/1000 if activation == "Repeat" else .10
                self.repeat_at = now + max(.05,period/(1+r.get("Acceleration",0)*max(0,amount-r["Threshold"])))
                return event
            if activation == "Toggle drag":
                event = {"toggle_drag":True}
            if activation == "Automatic" and motion == "No movement" and action in ("Move pointer", "Drag", "Reposition"):
                self.feedback = action.upper()
                self.dragging = "hold" in event
                if "pointer" in event:
                    event["pointer"] = target[:2]
                return event
            if activation == "Automatic" and motion in ("Right higher", "Right lower") and action in ("Scroll up","Scroll down","Volume up","Volume down"):
                volume = action.startswith("Volume")
                self.rate.maximum, self.rate.sensitivity = (5,.04) if volume else (36,.2)
                gap = amount*scale*(1 if action.endswith("up") else -1)
                tick = self.rate.from_gap(gap)
                if volume:
                    return event if tick else {}
                return tick or {}
            if r.get("Release") == "Return to start":
                if self.pending is r:
                    return {}
                self.pending = r
                return event
            if motion in self.SWIPES:
                self.suspend()
                self.cooldown = self.clock()+.65
                self.feedback = action.upper()
                return event
            self.done = True
            self.feedback = action.upper()+" • RELEASE"
            return event
        self.started = None
        self.rate.reset()
        return {}
