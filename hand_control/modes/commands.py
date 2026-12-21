import json
from time import monotonic

from ..paths import BINDINGS

from ..gestures.combinations import Combinations
from ..gestures.pinch import Pinch
from ..gestures.trackpad import Trackpad
from .mouse.bindings import Bindings


class CommandMode:
    """Discrete commands only. Deliberately excludes mouse clicks and movement."""

    shortcuts = {}

    def __init__(self, bindings=None, clock=monotonic):
        if bindings is None:
            bindings = json.loads(BINDINGS.read_text())
        self.side, _, _, self.comfort = Bindings.load(bindings)
        overrides = bindings.get("Mode shortcuts", {}).get(self.name, {})
        actions = {key: {"shortcut": action} if action != "Disabled" else {}
                   for key, action in (self.shortcuts | overrides).items()}
        self.custom = Combinations(bindings.get("Mode gestures", {}).get(self.name, []), self.comfort, clock, self.side, actions)
        self.pad = Trackpad(actions, clock, self.comfort)
        self.reset()

    def reset(self):
        self.pad.clear()
        self.feedback = None
        self.pinches = {}
        self.custom.reset()

    def update(self, hands):
        if self.custom.rules:
            if self.custom.missing(hands):
                self.reset()
                return {}
            self.pinches = {s:self.pinches.get(s) or Pinch(self.comfort, self.pad.clock) for s in hands}
            pinches = {s:f for s,h in hands.items() if (f := self.pinches[s].update(h))}
            event = self.custom.update(hands, pinches)
            if event is not None:
                self.pad.clear()
                self.feedback = self.custom.feedback
                return event
        if self.side not in hands:
            self.pad.clear()
            self.feedback = None
            return {}
        event = self.pad.update(hands[self.side])
        self.feedback = event.get("shortcut", "").upper() or None
        return event
