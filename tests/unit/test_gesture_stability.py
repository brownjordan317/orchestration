import unittest
from unittest.mock import Mock

from hand_control.core.state import StateManager
from hand_control.desktop.pointers.base import Pointer
from hand_control.desktop.pointers.desktop import DesktopPointer
from hand_control.gestures.combinations import Combinations
from hand_control.gestures.comfort import Comfort
from hand_control.gestures.pinch import Pinch
from hand_control.modes import Mouse
from tests.unit import test_modes


class GestureStabilityTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.mode = Mouse(clock=lambda: self.now)
        self.gate = StateManager()
        self.frame(None, None)

    @staticmethod
    def hand(finger, x, y, noise=None):
        hand = [(*p, 0) for p in test_modes.MouseTests.hand(finger, x, y)]
        if noise == "overlap":
            hand[16] = hand[Pinch.TIPS[finger]]
        if noise == "depth":
            hand[Pinch.TIPS[finger]] = (x-70, y, 52)
        if noise == "near":
            hand[Pinch.TIPS[finger]] = (x-32, y, 0)
        return hand

    def frame(self, left, right, noise=None, x=400, y=200):
        self.now += .04
        hands = {"Left": self.hand(left, 140, 200, noise),
                 "Right": self.hand(right, x, y)}
        return self.gate.resolve(self.mode, hands, self.mode.update(hands))

    def test_drag_is_one_press_and_release_across_noisy_frames(self):
        pointer = DesktopPointer.__new__(DesktopPointer)
        Pointer.__init__(pointer)
        pointer.buttons = Mock(left="left")
        pointer.mouse = Mock()
        for _ in range(6):
            pointer.emit(self.frame("index", None))
        for noise in ("depth", None, "overlap", None, "near", None):
            pointer.emit(self.frame("index", None, noise))
            self.assertTrue(pointer.held)
        pointer.emit(self.frame(None, None))
        pointer.mouse.press.assert_called_once_with("left")
        pointer.mouse.release.assert_called_once_with("left")

    def test_scroll_is_continuous_and_never_clicks(self):
        ticks = 0
        for noise in [None, "overlap", None, "depth", None, "near"] * 6:
            event = self.frame("index", "index", noise, y=340)
            self.assertTrue(self.mode.scrolling)
            self.assertFalse(event.keys() - {"scroll"})
            ticks += event.get("scroll", 0)
        self.assertLess(ticks, -28)
        self.assertEqual(self.frame(None, "index", y=340), {})
        self.assertEqual(self.mode.scroller.rate, 0)

    def test_zoom_continues_across_bad_depth_and_overlap(self):
        self.frame("middle", "middle")
        for noise, x in (("depth", 410), (None, 480), ("overlap", 480), (None, 560)):
            event = self.frame("middle", "middle", noise, x=x)
            self.assertFalse(self.mode.transform.ending)
            self.assertEqual(event, {} if noise else {"shortcut":"zoom in"})

    def test_sustained_marginal_separation_ends_hold(self):
        for _ in range(6):
            self.frame("index", None)
        for _ in range(5):
            result = self.frame("index", None, "near")
        self.assertFalse(self.mode.holding)
        self.assertEqual(result, {})

    def test_movement_hold_survives_threshold_crossing_and_occlusion(self):
        rule = {"Left":"Ring pinch", "Right":"", "Motion":"Swipe right",
                "Threshold":.8, "Action":"Left click", "Activation":"Hold"}
        for release in ("Release pose", "Return to start"):
            with self.subTest(release=release):
                combo = Combinations([rule | {"Release":release}], Comfort(), lambda:self.now)
                def move(x):
                    self.now += .08
                    return combo.update({"Left":self.hand("ring", x, 200)}, {"Left":"ring"})
                move(100)
                self.assertEqual(move(210), {"hold":"left"})
                self.assertEqual(move(170), {"hold":"left"})
                if release == "Return to start":
                    self.assertEqual(move(100), {})
                else:
                    combo.suspend()
                    self.assertEqual(move(100), {"hold":"left"})
                    self.assertEqual(move(100), {"hold":"left"})
                    self.assertEqual(combo.update({"Left":self.hand(None, 100, 200)}, {}), {})

    def test_extra_finger_cannot_acquire_an_ambiguous_press(self):
        self.frame("index", None)
        for _ in range(6):
            self.assertEqual(self.frame("index", None, "overlap"), {})
        self.assertFalse(self.mode.holding)

    def test_custom_hold_tolerates_one_dropped_finger_but_not_a_substitution(self):
        from tests.unit.test_finger_sets import FingerSetTests
        rule = {"Left":"Two fingers", "Right":"", "Motion":"No movement",
                "Threshold":.8, "Action":"Left click", "Activation":"Hold"}
        combo = Combinations([rule], Comfort(), lambda:self.now)
        def frame(tips):
            self.now += .04
            return combo.update({"Left":FingerSetTests.hand(tips)}, {})
        frame((8, 12))
        for tips in ((8, 12), (8,), (8, 12)):
            self.assertEqual(frame(tips), {"hold":"left"})
        self.assertEqual(frame((8, 16)), {})
