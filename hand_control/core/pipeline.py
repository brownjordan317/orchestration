from time import monotonic
from math import dist

from .state import StateManager
from ..actions.modifiers import ClickModifiers
from ..accessibility.preferences import Preferences
from ..accessibility.motor import MotorAssist
from ..accessibility.training import PersonalGestures
from ..modes import MODES
from ..tracking.identity import Identity
from ..gestures.pinch import Pinch
from ..gestures.finger_modifiers import FingerModifiers


class Pipeline:
    """Use one frame clock and the same recognition path for live and replay data."""

    def __init__(self, mode, settings=None):
        if settings is None:
            settings = self.default_settings()
        self.name = mode
        self.settings = settings
        self.modifiers = ClickModifiers(settings)
        self.now = 0
        self.mode = MODES[mode](settings, clock=lambda: self.now)
        self.finger_modifiers = FingerModifiers(settings)
        self.access = Preferences.load(settings)
        self.trained = PersonalGestures((settings or {}).get("Trained gestures", []) if mode=="mouse" else [])
        self.motor = MotorAssist(self.access,getattr(self.mode,"cursor_hand","Right"))
        self.identity = Identity(self.mode.comfort.confidence)
        self.manager = StateManager()
        self.last = None
        self.progress = 0

    @staticmethod
    def default_settings():
        import json
        from ..paths import BINDINGS
        return json.loads(BINDINGS.read_text())

    def process(self, detections, timestamp=None):
        self.now = monotonic() if timestamp is None else timestamp
        if self.last is not None and self.now-self.last > .4:
            self.mode.reset()
            self.motor.reset()
            self.finger_modifiers.reset()
            self.trained.reset()
            self.identity = Identity(self.mode.comfort.confidence)
            self.manager = StateManager()
        self.last = self.now
        hands = self.identity.assign(detections, self.now)
        if self.access["Hands"] != "Both":
            hands = {s:h for s,h in hands.items() if s == self.access["Hands"]}
        self.trained.matched = None
        self.mode.custom.fired = None
        self.previous_combo = getattr(self.mode, "combo", ())
        raw = self.mode.update(hands)
        if not getattr(getattr(self.mode, "families", None), "active", False) and not raw.keys()-{"move","lifted"} and not getattr(self.mode,"combo",None) and not getattr(self.mode,"scrolling",False) and not getattr(getattr(self.mode,"custom",None),"active",None):
            raw = self.trained.recognize(hands,self.now) or raw
        event = self.manager.resolve(self.mode, hands, raw)
        if self.name == "mouse":
            if self.trained.matched is None:
                self.modifiers.apply(self.mode, event, self.previous_combo)
                self.finger_modifiers.apply(self.mode, event)
                self.mode.families.apply(event, self.mode)
            self.motor.apply(event, hands, self.now, self.manager.state.value in ("Pointing","Dragging"))
        feedback = getattr(self.mode, "feedback", None)
        if feedback:
            event["feedback"] = feedback
        self.progress = 0
        contact_hand = "Right" if self.access["Hands"] == "Right" else "Left"
        if contact_hand in hands and self.name == "mouse" and self.access["Contact"]!="No pinch":
            h = hands[contact_hand]
            width = max(dist(h[5], h[17]), .75*dist(h[0], h[9]))
            finger = next((name for name in Pinch.TIPS if name.capitalize() not in self.access["Ignored fingers"]), "index")
            gap = dist(*(h[i] for i in Pinch.contacts(self.access["Contact"],finger)))/max(width,1)
            c = self.mode.comfort
            self.progress = max(0, min(1, (c.release-gap)/(c.release-c.contact)))
        return hands, event
