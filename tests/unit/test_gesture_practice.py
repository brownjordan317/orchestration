import json
import unittest

from hand_control.core.gesture_practice import GesturePractice
from hand_control.paths import BINDINGS
from tests.unit import test_modes
from tests.unit import test_finger_sets


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(BINDINGS.read_text())

    @staticmethod
    def detection(hand, side="Right"):
        return {"points": [(*p, 0) for p in hand], "side": side, "score": .99}

    def test_same_action_different_pose_does_not_pass(self):
        target = {"Left":"Ring only", "Right":"", "Action":"Mute",
                  "Threshold":.8, "Motion":"No movement"}
        config = self.config | {"Gestures":[target, target | {"Left":"Middle only"}]}
        session = GesturePractice("mouse", config, target)
        for i, finger in enumerate((12, 12, 12, 16, 16, 16)):
            hand = test_finger_sets.FingerSetTests.hand((finger,), 150)
            session.process([self.detection(hand, "Left")], i*.04)
            if i < 5:
                self.assertFalse(session.success)
        self.assertTrue(session.success)

    def test_only_selected_swipe_direction_counts(self):
        recipe = {"Source":None, "Left":"", "Right":"Two fingers",
                  "Motion":"Swipe left", "Action":"Back"}
        self.config["Swipes"]["2 fingers right"] = "Back"
        session = GesturePractice("mouse", self.config, recipe)
        for i, x in enumerate((200, 260, 340, 340, 280, 200)):
            hand = test_finger_sets.FingerSetTests.hand((8, 12), x)
            session.process([self.detection(hand)], i*.04 + (1 if i >= 3 else 0))
            if i < 5:
                self.assertFalse(session.success)
        self.assertTrue(session.success)

    def test_pinch_release_is_counted(self):
        recipe = {"Source":None, "Left":"Middle pinch", "Right":"",
                  "Motion":"Pinch", "Action":"Right click"}
        session = GesturePractice("mouse", self.config, recipe)
        for i, finger in enumerate((None, "middle", "middle", None)):
            session.process([self.detection(test_modes.MouseTests.hand(finger), "Left")], i*.04)
        self.assertTrue(session.success)
