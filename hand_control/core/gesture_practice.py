from .pipeline import Pipeline
from ..gestures.combinations import Combinations
from ..gestures.finger_sets import FingerSets
from ..modes.mouse.bindings import Bindings


class GesturePractice:
    """Score only the selected binding against a private copy of the staged profile."""

    def __init__(self, mode, config, recipe, learned=None):
        self.recipe = recipe
        self.learned = learned
        self.pipeline = Pipeline(mode, config)
        self.mode = self.pipeline.mode
        self.custom = learned is None and "Source" not in recipe
        self.success = False

    def process(self, detections, now):
        previous = getattr(self.mode, "combo", ())
        hands, event = self.pipeline.process(detections, now)
        self.success |= self.matches(event, previous)
        return hands, event

    def matches(self, event, previous):
        mode, rule = self.mode, self.recipe
        output = event.keys() - {"feedback"}
        if self.learned is not None:
            return bool(output) and self.pipeline.trained.matched == self.learned
        if self.custom:
            return bool(output) and mode.custom.fired == rule
        if mode.custom.fired or self.pipeline.trained.matched is not None:
            return False
        action, motion = rule["Action"], rule["Motion"]
        if motion == "Pinch":
            if action == "Media wheel":
                return bool(mode.wheel)
            combo = dict(previous if "click" in event else mode.combo)
            return (all(not rule[s] or combo.get(s) == Combinations.PINCHES.get(rule[s])
                        for s in ("Left", "Right"))
                    and event.get("click", event.get("hold")) == Bindings.ACTIONS[action])
        if action == "Move pointer":
            return "move" in event and "hold" not in event
        if action == "Drag":
            return event.get("hold") == "left" and "move" in event
        if action == "Reposition":
            return bool(event.get("lifted"))
        if action in ("Scroll up", "Scroll down"):
            return event.get("scroll", 0) * (1 if action == "Scroll up" else -1) > 0
        if motion in Combinations.SWIPES:
            if rule["Left"] and rule["Right"]:
                return bool(mode.wheel) and event.get("shortcut") == action.lower()
            pose = rule["Left"] or rule["Right"]
            key = f"{len(FingerSets.TIPS[pose])} fingers {motion.split()[-1]}"
            return bool(output) and any(pad.last_swipe == (key, self.pipeline.now)
                                        for pad in (mode.pad, mode.custom.pad))
        return event.get("shortcut") == action.lower()
