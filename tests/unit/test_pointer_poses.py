import unittest

from hand_control.modes import Mouse
from hand_control.modes.mouse.bindings import Bindings
from tests.unit import test_modes


class PointerPoseTests(unittest.TestCase):
    hand = staticmethod(test_modes.MouseTests.hand)
    palm = staticmethod(test_modes.MouseTests.palm)

    def test_disabled_controls_do_not_move_or_lift(self):
        m = Mouse({"Pointer poses": {"Move pointer": "Disabled", "Reposition": "Disabled"}})
        for pose in (self.hand, self.palm):
            for x in (120, 200, 300):
                self.assertEqual(m.update({"Right":pose(x=x)}), {})

    def test_pointer_can_use_palm_and_lift_with_index(self):
        m = Mouse({"Pointer poses": {"Move pointer":"Open palm", "Reposition":"Index only"}})
        self.assertEqual(m.update({"Right":self.palm(200)}), {})
        self.assertIn("move", m.update({"Right":self.palm(250)}))
        self.assertEqual(m.update({"Right":self.hand()}), {"lifted": True})
        self.assertEqual(m.update({"Right":self.palm(350)}), {})

    def test_specific_finger_and_disabled_drag(self):
        m = Mouse({"Pointer poses":{"Move pointer":"Middle only"}})
        for x in (100, 130):
            self.assertEqual(m.update({"Right": self.hand(x=x)}), {})
        for x in (100, 130):
            h = self.hand(x=x)
            h[8], h[12] = h[12], h[8]
            event = m.update({"Right":h})
        self.assertIn("move", event)
        m = Mouse({"Pointer poses":{"Move pointer":"Disabled"}, "Left hand":{"Thumb to index":"Left click"}})
        m.update({"Left":self.hand(), "Right":self.hand()})
        for x in (100, 130, 170):
            event = m.update({"Left":self.hand("index"), "Right":self.hand(x=x)})
        self.assertEqual(event, {"hold":"left"})

    def test_duplicate_pose_and_overlapping_fingers(self):
        for a,b in (("One finger","Index only"), ("Pinky only","One finger"),
                    ("Open palm","Open palm"), ("Ring only","Ring only")):
            with self.assertRaisesRegex(ValueError, "same pose"):
                Bindings.load({"Pointer poses":{"Move pointer":a, "Reposition":b}})

    def test_same_movement_cannot_be_reused_with_another_threshold(self):
        r = {"Left":"Ring pinch", "Right":"Ring pinch", "Motion":"Pull apart",
             "Threshold":.7, "Action":"Mute"}
        with self.assertRaisesRegex(ValueError, "Mute already uses"):
            Bindings.load({"Gestures":[r, r | {"Action":"Next track", "Threshold":1.25}]})
