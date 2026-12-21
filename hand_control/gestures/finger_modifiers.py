from ..actions.modifiers import ClickModifiers
from .pinch import Pinch


class FingerModifiers:
    """Sample extra thumb contacts and latch the keys through release."""

    FIELD = "Finger modifiers"

    @classmethod
    def read(cls, config):
        mapping = config.get(cls.FIELD, {})
        if not isinstance(mapping, dict) or any(
                finger not in Pinch.TIPS or key not in ClickModifiers.KEYS
                for finger, key in mapping.items()):
            raise ValueError("Choose a finger and a supported modifier key.")
        return mapping

    def __init__(self, config):
        self.mapping = self.read(config)
        self.reset()

    def reset(self):
        self.pinch = None
        self.sample = ()
        self.locked = False
        self.keys = ()

    def apply(self, mode, event):
        if not self.mapping:
            return
        combo = mode.combo
        if not combo:
            if self.pinch and "click" in event and not mode.custom.fired:
                self.merge(event)
            self.reset()
            return
        if len(combo) != 1 or combo[0][0] != "Left" or mode.paired:
            self.reset()
            return
        finger = combo[0][1]
        if finger != self.pinch:
            self.reset()
            self.pinch = finger
        if not self.locked and "Left" in mode.hands:
            extra = mode.hands["Left"].extra
            if extra and extra == self.sample:
                self.keys = tuple(key for name, key in self.mapping.items() if name in extra)
                self.locked = True
            self.sample = extra
        if "hold" in event:
            self.locked = True
            self.merge(event)

    def merge(self, event):
        if self.keys:
            event["modifiers"] = list(dict.fromkeys((*event.get("modifiers", ()), *self.keys)))
