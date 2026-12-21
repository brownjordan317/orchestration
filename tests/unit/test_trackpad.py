import unittest
from unittest.mock import patch

from hand_control.modes import Mouse


class TrackpadTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()
        self.now = 0
        self.mouse.pad.clock = lambda: self.now

    def frame(self, count, x=300, y=200, side="Right", left=False):
        hand = [(x, y, 0)] * 21
        hand[0] = (x, y+100, 0)
        hand[4] = (x-105, y, 0)
        for j, i in enumerate((8, 12, 16, 20)):
            px = x + 30*j - 45
            hand[i-3] = (px, y, 0)
            hand[i-2] = (px, y-35, 0)
            hand[i] = (px, y-90 if j < count else y+15, 0)
        self.now += .04
        hands = {side: hand}
        if left:
            hands["Left"] = [(px-160, py-y+300, z) for px, py, z in hand]
        return self.mouse.update(hands)

    def test_mac_swipes(self):
        with patch.dict("os.environ", HAND_CONTROL_HOST="darwin"):
            self.mouse = Mouse()
        self.mouse.pad.clock = lambda: self.now
        for dx, dy, key in ((-1, 0, "right"), (1, 0, "left"), (0, -1, "up"), (0, 1, "down")):
            self.now += 1
            events = [self.frame(3, 300+dx*i, 200+dy*i) for i in (0, 45, 95, 140, 60, 0)]
            self.assertEqual([e for e in events if e], [{"mac": key}])

    def test_three_fingers_override_scroll_with_both_hands(self):
        with patch.dict("os.environ", HAND_CONTROL_HOST="darwin"):
            self.mouse = Mouse()
        self.mouse.pad.clock = lambda: self.now
        for dx, dy, key in ((-1, 0, "right"), (1, 0, "left"), (0, -1, "up"), (0, 1, "down")):
            self.now += 1
            events = []
            for i in range(6):
                self.now += .05
                events.append(self.frame(2 if i == 2 else 3, 300+dx*i*28, 150+dy*i*28, left=True))
            self.assertEqual([e for e in events if e], [{"mac": key}])
            self.assertFalse(self.mouse.scroller.rate)

    def test_directions_and_return_stroke(self):
        with patch.dict("os.environ", HAND_CONTROL_HOST="linux"):
            self.mouse = Mouse()
        self.mouse.pad.clock = lambda: self.now
        for count, key, left, right in ((2, "navigate", "back", "forward"),
                                        (3, "window", "previous", "next")):
            for sign, action in ((-1, left), (1, right)):
                self.now += 1
                events = [self.frame(count, 300+sign*x) for x in (0, 50, 95, 140, 60, 0)]
                self.assertEqual([e for e in events if e], [{key: action}])

    def test_one_finger_only_and_reanchor(self):
        self.assertEqual(self.frame(1), {})
        self.assertIn("move", self.frame(1, 330))
        for count in (0, 2, 3, 4):
            for x in (300, 315):
                self.assertNotIn("move", self.frame(count, x))
        self.assertEqual(self.frame(1, 380), {})

    def test_no_single_hand_scroll(self):
        for side in ("Left", "Right"):
            for y in (200, 180, 140, 100, 200, 300):
                self.assertNotIn("scroll", self.frame(2, y=y, side=side))

    def test_no_left_swipes_or_mixed_count_strokes(self):
        for x in (200, 240, 280, 320):
            self.assertEqual(self.frame(2, x, side="Left"), {})
        for count, x in ((2, 200), (2, 240), (3, 280), (3, 320)):
            self.assertEqual(self.frame(count, x), {})

    def test_short_swipes_do_not_trigger_navigation(self):
        for count in (2, 3):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                self.now += 1
                for offset in (0, 40, 80, 110, 60, 0):
                    self.assertEqual(self.frame(count, 300+dx*offset, 200+dy*offset), {})

    def test_long_fast_swipe(self):
        for i in range(7):
            event = self.frame(2, x=200+i*23)
        self.assertEqual(event, {"navigate": "forward"})

    def test_brief_occlusion_preserves_swipe(self):
        self.mouse.gap.clock = lambda: self.now
        self.frame(2, 200)
        self.frame(2, 260)
        self.assertEqual(self.mouse.update({}), {})
        self.now += .1
        self.assertEqual(self.frame(2, 345), {"navigate": "forward"})

    def test_custom_binding(self):
        self.mouse = Mouse({"Swipes": {"2 fingers left": "Next window"}})
        self.mouse.pad.clock = lambda: self.now
        for x in (350, 290, 210):
            event = self.frame(2, x)
        self.assertEqual(event, {"window": "next"})
