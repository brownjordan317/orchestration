import unittest

from hand_control.gestures.pinch import Pinch
from hand_control.gestures.combinations import Combinations
from hand_control.gestures.comfort import Comfort
from hand_control.modes import Mouse
from tests.unit import test_modes


class PinchPointTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.mouse = Mouse(clock=lambda: self.now)
        self.frame(None)

    def frame(self, finger, dx=0, dy=0, wrist=0):
        self.now += .08
        hands = {side: test_modes.MouseTests.hand(finger, x=x)
                 for side, x in (("Left", 150), ("Right", 400))}
        h = hands["Right"]
        h[0] = (400, 295+wrist)
        if finger:
            for i in (4, Pinch.TIPS[finger]):
                x, y = h[i]
                h[i] = (x+dx, y+dy)
        return self.mouse.update(hands)

    def test_midpoint_uses_selected_tip_and_ignores_depth(self):
        h = [(0, 0, 0)]*21
        h[4], h[20] = (30, 41, 12), (37, 54, -1)
        self.assertEqual(Pinch.point(h, "pinky"), (33.5, 47.5))

    def test_scroll_follows_contact_even_when_wrist_moves_opposite(self):
        for _ in range(6):
            self.assertEqual(self.frame("index", wrist=75), {})
        self.frame("index", dy=-100, wrist=40)
        self.assertGreater(self.frame("index", dy=-100, wrist=40)["scroll"], 0)
        self.assertEqual(self.frame("index", wrist=-70), {})
        self.assertEqual(self.mouse.scroller.rate, 0)

    def test_volume_uses_pinky_contacts(self):
        for _ in range(8):
            self.assertEqual(self.frame("pinky", wrist=-65), {})
        events = [self.frame("pinky", dy=-110) for _ in range(6)]
        self.assertIn({"shortcut":"volume up"}, events)

    def test_middle_contacts_control_transform(self):
        self.frame("middle")
        self.assertEqual(self.frame("middle", wrist=130), {})
        self.assertEqual(self.frame("middle", dx=-65), {"shortcut":"zoom out"})

    def test_turn_uses_contact_angle(self):
        self.frame("middle")
        self.assertEqual(self.frame("middle", dy=-120), {"shortcut":"rotate left"})

    def test_custom_mixed_pinches_use_their_own_fingertips(self):
        rule = {"Left":"Ring pinch", "Right":"Index pinch", "Motion":"Right lower",
                "Threshold":.5, "Action":"Mute"}
        custom = Combinations([rule], Comfort())
        fingers = {"Left":"ring", "Right":"index"}
        hands = {side:test_modes.MouseTests.hand(f) for side,f in fingers.items()}
        custom.update(hands, fingers)
        hands["Right"][0] = (200, 390)
        self.assertEqual(custom.update(hands, fingers), {})
        hands["Right"][4] = (120, 270)
        hands["Right"][8] = (130, 270)
        self.assertEqual(custom.update(hands, fingers), {"shortcut":"mute"})
