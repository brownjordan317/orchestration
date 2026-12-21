from time import monotonic

from .comfort import Comfort
from .trackpad import Trackpad
from .scroll import HeightScroll


class RadialMenu:
    """Both pinky pinches control volume. Only a right-hand swipe can change tracks."""

    OFFSETS = {"up": (0, -73), "down": (0, 73), "left": (-86, 0), "right": (86, 0)}
    ITEMS = {"up": "Volume +", "down": "Volume -", "left": "Previous", "right": "Next"}
    TRACKS = {"2 fingers left": {"shortcut": "previous track"},
              "2 fingers right": {"shortcut": "next track"}}

    def __init__(self, clock=monotonic, comfort=Comfort()):
        self.volume = HeightScroll(clock, maximum=5, sensitivity=.04, finger="pinky",kind=comfort.contact_type)
        self.selection = None
        self.pad = Trackpad(self.TRACKS, clock, comfort)
        self.control = None
        self.trigger = "pinky"

    def suspend(self):
        self.selection = None
        self.volume.reset()
        self.pad.clear()

    def adjust_volume(self, hands):
        self.pad.clear()
        self.control = "volume"
        tick = self.volume.update(hands)
        self.selection = ("up" if self.volume.rate > 0 else "down") if self.volume.rate else None
        return {"shortcut": "volume "+self.selection} if tick else {}

    def update(self, right):
        if right is None or self.pad.extended(right) != (8, 12):
            self.pad.clear()
            return {}
        event = self.pad.update(right, (8, 12))
        if event:
            self.control = "tracks"
            self.selection = "left" if event["shortcut"] == "previous track" else "right"
        return event
