import unittest
from unittest.mock import MagicMock

from hand_control.actions.shortcuts import Shortcuts
from hand_control.core.state import StateManager
from hand_control.modes import Mouse
from tests.unit import test_modes


class AdvancedTests(unittest.TestCase):
    hand = staticmethod(test_modes.MouseTests.hand)
    palm = staticmethod(test_modes.MouseTests.palm)

    def setUp(self):
        self.now = 0
        self.mouse = Mouse(clock=lambda: self.now)
        self.gate = StateManager()
        self.frame()

    def frame(self, left=None, right=None, x=140, y=200, rx=400, ry=200, hide=None):
        return self.send({s: h for s, h in (("Left", self.hand(left, x, y)),
                                            ("Right", self.hand(right, rx, ry))) if s != hide})

    def send(self, hands):
        self.now += .04
        return self.gate.resolve(self.mouse, hands, self.mouse.update(hands))

    def test_spread_and_release_without_right_click(self):
        self.frame("middle")
        self.frame("middle")
        self.frame("middle", "middle")
        self.assertEqual(self.frame("middle", "middle", rx=470), {"shortcut":"zoom in"})
        self.assertEqual(self.frame("middle", "middle", rx=390), {"shortcut":"zoom out"})
        for _ in range(3):
            self.assertEqual(self.frame("middle"), {})
        self.assertEqual(self.frame(), {})

    def test_turn_and_lock(self):
        self.frame("middle", "middle")
        self.assertEqual(self.frame("middle", "middle", ry=340), {"shortcut":"rotate right"})
        self.assertEqual(self.frame("middle", "middle", rx=520, ry=400), {})
        self.assertEqual(self.frame("middle", "middle", ry=190), {"shortcut":"rotate left"})

    def test_gap_reanchors(self):
        self.frame("middle", "middle")
        self.assertEqual(self.frame("middle", hide="Right"), {})
        self.assertEqual(self.frame("middle", "middle", rx=530), {})
        self.assertEqual(self.frame("middle", "middle", rx=440), {"shortcut":"zoom out"})

    def test_left_horizontal_motion_never_changes_track(self):
        for x in (60, 220, 140):
            self.frame("pinky")
            self.assertEqual(self.frame("pinky", x=x, rx=550), {})
            self.assertEqual(self.frame(x=x), {})

    def media_swipe(self, sign, y=200):
        results = []
        for step in (0, 50, 95, 145):
            x = 400+step*sign
            right = self.hand(x=x)
            right[12] = (x+25, 120)
            results.append(self.send({"Left":self.hand("pinky", 140, y), "Right":right}))
        return [e for e in results if e]

    def test_right_swipe_changes_tracks_and_locks_out_volume(self):
        for sign, action in ((1, "next track"), (-1, "previous track")):
            self.frame("pinky")
            self.assertEqual(self.media_swipe(sign), [{"shortcut": action}])
            self.assertEqual(self.frame("pinky", y=120), {})
            self.assertEqual(self.frame(), {})

    def test_volume_locks_out_tracks(self):
        self.frame("pinky")
        self.frame("pinky", "pinky", ry=80)
        self.assertEqual(self.media_swipe(1, 140), [])
        self.assertEqual(self.frame(), {})

    def test_wheel_occlusion_does_not_commit(self):
        self.frame("pinky")
        self.frame("pinky", x=220)
        self.frame(hide="Left")
        self.assertEqual(self.frame(), {})

    def test_volume_uses_relative_height_and_repeats(self):
        for y in (90, 210, 330):
            self.assertEqual(self.frame("pinky", y=y), {})
        def ticks(ry):
            return [e for _ in range(26) if (e := self.frame("pinky", "pinky", ry=ry))]
        self.assertEqual(ticks(220), [])
        slow = ticks(145)
        fast = ticks(40)
        self.assertGreater(len(fast), len(slow))
        self.assertTrue(slow)
        self.assertTrue(all(e == {"shortcut":"volume up"} for e in slow+fast))
        self.assertEqual(ticks(200), [])
        self.assertEqual(ticks(360), [{"shortcut":"volume down"}]*5)
        self.assertEqual(self.frame(None, "pinky"), {})
        self.assertEqual(ticks(40), [])
        self.assertEqual(self.frame(), {})

    def test_volume_pauses_during_missing_hand(self):
        for _ in range(5):
            self.frame("pinky", "pinky", ry=40)
        self.assertEqual(self.frame("pinky", hide="Right"), {})
        self.assertEqual(self.frame("pinky", "pinky", ry=40), {})
        self.assertEqual(self.frame("pinky", "pinky", ry=40), {})

    def test_four_fingers_with_tucked_thumb(self):
        for dx, dy, expected in ((1, 0, "next app"), (-1, 0, "previous app"),
                                 (0, 1, "show desktop"), (0, -1, None)):
            self.now += 1
            events = []
            for step in (0, 45, 90, 140, 180, 50, 0):
                h = self.palm(300+dx*step)
                h[4] = h[5]
                events.append(self.send({"Right":[(x,y+dy*step) for x,y in h]}))
            self.assertEqual([e for e in events if e], [{"shortcut":expected}] if expected else [])

    def test_open_palm_keeps_lifting(self):
        self.mouse = Mouse({"Pointer poses": {"Reposition": "Open palm"}})
        for x in (200, 270, 345, 400):
            self.assertEqual(self.send({"Right": self.palm(x)}), {"lifted":True})

    def test_mac_keys(self):
        for action, chord in Shortcuts.MAC.items():
            device = MagicMock()
            Shortcuts.desktop(device, {k:k for k in chord}, action, True)
            device.tap.assert_called_once_with(chord[-1])
