import unittest
from itertools import combinations

from hand_control.accessibility.preferences import Preferences
from hand_control.gestures.combinations import Combinations
from hand_control.gestures.comfort import Comfort
from hand_control.gestures.finger_sets import FingerSets
from hand_control.gestures.trackpad import Trackpad
from hand_control.modes.mouse.bindings import Bindings


class FingerSetTests(unittest.TestCase):
    @staticmethod
    def hand(tips, x=0):
        points = [(x, 0)] * 21
        points[0] = (x, 100)
        points[2:5] = [(x-45, 50), (x-75, 30), (x-110, 5)] if 4 in tips else [
            (x-45, 50), (x-40, 30), (x-25, 20)]
        for index, tip in enumerate((8, 12, 16, 20)):
            px = x-45+30*index
            points[tip-3] = (px, 0)
            points[tip-2] = (px, -35)
            points[tip] = (px, -90 if tip in tips else 15)
        return points

    def test_every_nonempty_set_has_a_unique_pose_and_label(self):
        matcher = Combinations([], Comfort())
        labels = set()
        for count in range(1, 6):
            for tips in combinations((4, 8, 12, 16, 20), count):
                hand = self.hand(tips)
                pose = matcher.pose(hand, None)
                self.assertEqual(FingerSets.TIPS[pose], tips)
                self.assertIn(pose, Combinations.POSES)
                labels.add(FingerSets.label(pose))
        self.assertEqual(len(labels), 31)
        self.assertIsNone(matcher.pose(self.hand(()), None))

    def test_native_swipes_require_the_exact_set(self):
        for count in (2, 3, 4):
            for tips in combinations((4, 8, 12, 16, 20), count):
                pad = Trackpad({f"{count} fingers right": {"shortcut": "next"}}, lambda: x/1000)
                for x in (0, 60, 140):
                    event = pad.update(self.hand(tips, x))
                self.assertEqual(bool(event), tips == (8, 12, 16, 20)[:count], tips)

    def test_nonstandard_trio_cannot_complete_another_trios_swipe(self):
        pad = Trackpad({"3 fingers right": {"shortcut": "next"}}, lambda: x*.05)
        for x, tips in enumerate(((8, 12, 16), (8, 12, 16), (8, 12, 20), (8, 12, 16))):
            self.assertFalse(pad.update(self.hand(tips, x*80)))

    def test_relative_motion_between_two_exact_poses(self):
        rule = {"Left":"Thumb + Ring", "Right":"Index + Ring + Pinky",
                "Motion":"Pull apart", "Threshold":.5, "Action":"Mute"}
        Bindings.load({"Gestures":[rule]})
        matcher = Combinations([rule], Comfort())
        left = self.hand((4, 16))
        self.assertIsNone(matcher.update({"Left":left, "Right":self.hand((8, 12, 16))}, {}))
        matcher.update({"Left":left, "Right":self.hand((8, 16, 20), 200)}, {})
        self.assertEqual(matcher.update({"Left":left, "Right":self.hand((8, 16, 20), 300)}, {}),
                         {"shortcut":"mute"})

    def test_starter_uses_specific_available_fingers(self):
        cfg = Preferences.setup({}, {"Hands":"Right", "Ignored fingers":["Index"], "Contact":"No pinch"})
        self.assertEqual(cfg["Pointer poses"]["Move pointer"], "Middle only")
        self.assertEqual(cfg["Gestures"][0]["Right"], "Middle + Ring")
        self.assertEqual(cfg["Gestures"][1]["Right"], "Middle + Ring + Pinky")
        Bindings.load(cfg)
