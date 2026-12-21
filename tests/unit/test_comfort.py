import unittest

from hand_control.modes import Mouse
from hand_control.modes.mouse.motion import Motion
from tests.unit import test_modes


class ComfortTests(unittest.TestCase):
    hand = staticmethod(test_modes.MouseTests.hand)

    def test_speed_changes_gain_for_equal_travel(self):
        def travel(dt):
            now = 0
            motion = Motion(clock=lambda: now)
            motion.move((0, 0))
            now = dt
            return motion.move((10, 0))["move"][0]
        self.assertLess(travel(.2), travel(.016))
        self.assertLess(travel(.2), 5.5)
        self.assertGreater(travel(.016), 5.5)

    def test_bent_finger_hysteresis(self):
        mode = Mouse()
        hand = self.hand()
        hand[6] = (150, 170)
        for extension, active in ((8, False), (12, True), (7, True), (4, False)):
            hand[8] = (150, 170-extension)
            mode.update({"Right": hand})
            self.assertEqual(bool(mode.pad.fingers), active)

    def test_short_wrist_swipe_is_ignored(self):
        mode = Mouse()
        mode.pad.clock = lambda: now
        for i in range(4):
            now = i*.04
            hand = self.hand()
            hand[12] = (210, 120)
            hand[0] = (200+i*17, 295)
            result = mode.update({"Right": hand})
            self.assertEqual(result, {})

    def test_low_hands_never_suspend_input(self):
        mode = Mouse()
        mode.update({"Left": self.hand(y=340), "Right": self.hand(y=340)})
        event = mode.update({"Left": self.hand(y=340), "Right": self.hand(x=240, y=340)})
        self.assertIn("move", event)
        self.assertEqual(mode.update({}), {})
        self.assertEqual(mode.update({"Right": self.hand(y=350)}), {})
        self.assertIn("move", mode.update({"Right": self.hand(x=230, y=350)}))

    def test_invalid_thresholds(self):
        with self.assertRaises(ValueError):
            Mouse({"Comfort": {"Occlusion grace milliseconds": -1}})
