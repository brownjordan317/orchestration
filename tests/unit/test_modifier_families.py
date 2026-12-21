import unittest

from hand_control.core.modifier_practice import ModifierPractice
from hand_control.core.pipeline import Pipeline
from hand_control.gestures.modifier_families import ModifierFamilies
from hand_control.modes.mouse.bindings import Bindings
from tests.unit import test_pipeline
from tests.unit.test_click_modifiers import TracePointer


class FamilyTests(unittest.TestCase):
    def setUp(self):
        self.config = Pipeline.default_settings() | {
            ModifierFamilies.FIELD: ModifierFamilies.PRESET, ModifierFamilies.STICKY: True}
        self.pipeline = Pipeline("mouse", self.config)
        self.pointer = TracePointer()
        self.now = 0
        self.frame()

    @staticmethod
    def hands(left=None, right=None, x=400):
        detect = test_pipeline.PipelineTests.detection
        return [detect("Left", 150, finger=left), detect("Right", x, finger=right)]

    def frame(self, left=None, right=None, x=400, missing=None, dt=.04):
        self.now += dt
        data = [d for d in self.hands(left,right,x) if d["side"] != missing]
        event = self.pipeline.process(data, self.now)[1]
        self.pointer.emit(event)
        return event

    def test_steer_before_during_and_between_both_drags(self):
        self.frame(None,"ring")
        self.assertIn("move", self.frame(None,"ring",425))
        for finger, button in (("index","left"),("ring","middle")):
            self.frame(finger,"ring",425)
            down = self.frame(finger,"ring",425)
            self.assertEqual(down["hold"],button)
            self.assertEqual(down["modifiers"],["shift"])
            self.assertGreater(self.frame(finger,"ring",465)["move"][0],0)
            self.frame(None,"ring",465)
            self.assertFalse(self.pointer.held)
            self.assertIn("move",self.frame(None,"ring",425))
        self.frame()
        self.assertEqual([t for t in self.pointer.trace if t != "move"], [
            ("shift", True), ("left", True), ("left", False), ("shift", False),
            ("shift", True), ("middle", True), ("middle", False), ("shift", False)])
        self.assertIsNone(self.pipeline.mode.families.pending)

    def test_sticky_only_next_click_and_expiry(self):
        for _ in range(2):
            self.frame(None,"pinky")
        self.assertIn("next click", self.frame()["feedback"])
        for _ in range(2):
            self.frame("index")
            self.frame("index")
            self.frame()
        self.assertEqual(self.pointer.trace, [("ctrl",True), ("click","left"), ("ctrl",False), ("click","left")])
        self.frame(None,"ring")
        self.frame(None,"ring")
        self.frame()
        for _ in range(20):
            self.frame(dt=.3)
        self.assertIsNone(self.pipeline.mode.families.pending)

    def test_cancel_sticky_and_steering_does_not_arm(self):
        for _ in range(2):
            self.frame(None,"ring")
            self.frame(None,"ring")
            self.frame()
        self.assertIsNone(self.pipeline.mode.families.pending)
        self.frame(None,"ring")
        self.frame(None,"ring",465)
        self.frame()
        self.assertIsNone(self.pipeline.mode.families.pending)
        self.assertFalse(self.pointer.held)

    def test_release_right_first_and_no_extra_click(self):
        self.frame("index","pinky")
        self.frame("index","pinky")
        self.frame("index")
        self.frame("index")
        self.frame()
        self.assertEqual(self.pointer.trace, [("ctrl",True), ("left", True), ("left",False), ("ctrl",False)])

    def test_sticky_drag_and_scroll_cancel(self):
        self.frame(None,"ring")
        self.frame(None,"ring")
        self.frame()
        self.frame("index","index")
        self.assertIsNone(self.pipeline.mode.families.pending)
        self.frame()
        self.frame(None,"ring")
        self.frame(None,"ring")
        self.frame()
        self.frame("ring")
        self.frame("ring",dt=.2)
        event = self.frame("ring",x=445)
        self.assertIn("move", event)
        self.assertEqual(event["modifiers"], ["shift"])
        self.frame()
        self.assertFalse(self.pointer.held)

    def test_gap_freezes_motion_and_timeout_releases(self):
        self.frame("ring","ring")
        self.frame("ring","ring")
        self.assertTrue(self.pointer.held)
        self.assertNotIn("move", self.frame("ring","ring", missing="Right"))
        self.assertNotIn("move", self.frame("ring","ring", 480))
        self.assertTrue(self.pointer.held)
        self.frame("ring","ring", missing="Left")
        self.frame("ring","ring", missing="Left",dt=.3)
        self.assertFalse(self.pointer.held)

    def test_media_and_scroll_keep_priority(self):
        self.frame(None,"pinky")
        self.frame("pinky","pinky")
        self.assertEqual(self.pipeline.mode.wheel.control,"volume")
        self.frame()
        self.frame("index","index")
        self.assertTrue(self.pipeline.mode.scrolling)
        self.assertFalse(self.pointer.trace)

    def test_conflicts_and_alternates(self):
        for finger in ("index","middle"):
            with self.assertRaisesRegex(ValueError,"already used"):
                Bindings.load(self.config | {ModifierFamilies.FIELD:{finger:"shift"}})
        Bindings.load(self.config | {ModifierFamilies.FIELD:{"ring":"ctrl","pinky":"ctrl"}})
        rule = {"Left":"", "Right":"Ring pinch", "Motion":"No movement", "Threshold":.8,"Action":"Mute"}
        with self.assertRaisesRegex(ValueError,"Mute"):
            Bindings.load(self.config | {"Gestures":[rule]})

    def test_fit_only_accepts_a_stable_available_pair(self):
        p = ModifierPractice("mouse",self.config,{"Learn modifier":"shift"})
        p.process(self.hands(),0)
        for i in range(1,22):
            p.process(self.hands("index","index"),i*.04)
        self.assertFalse(p.success)
        self.assertIn("Scroll",p.message)
        p.process(self.hands(),.9)
        for i in range(1,22):
            p.process(self.hands("index","ring"),.9+i*.04)
        self.assertTrue(p.success)
        self.assertEqual(p.mapping["ring"],"shift")
