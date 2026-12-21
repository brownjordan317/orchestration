import unittest

from hand_control.core.pipeline import Pipeline
from hand_control.modes.mouse.bindings import Bindings
from tests.unit.test_click_modifiers import TracePointer
from tests.unit import test_pipeline


class FingerModifierTests(unittest.TestCase):
    def setUp(self):
        self.config = {"Left hand": {"Thumb to index":"Left click", "Thumb to ring":"Middle click",
                                     "Thumb to middle":"Right click"},
                       "Both hands":{"Left thumb to index + Right thumb to index":"Scroll"},
                       "Finger modifiers":{"middle":"shift"}}
        self.pointer = TracePointer()
        self.pipeline = Pipeline("mouse", self.config)
        self.frame(0)

    def frame(self, now, pinch=None, contacts=(), raised=(), x=400, right=None):
        left = test_pipeline.PipelineTests.detection("Left", 150, finger=pinch)
        for i, tip in enumerate(contacts):
            left["points"][tip] = (70, 190 + i*20, 0)
        for tip in raised:
            left["points"][tip] = (200, 100, 0)
        event = self.pipeline.process([left, test_pipeline.PipelineTests.detection("Right", x, finger=right)], now)[1]
        self.pointer.emit(event)
        return event

    def test_shift_drag_both_buttons_and_relax_after_press(self):
        for start, finger in ((0, "index"), (.5, "ring")):
            self.frame(start+.04, finger, (12,))
            self.frame(start+.08, finger, (12,))
            self.frame(start+.21, finger)
            self.frame(start+.25, finger, x=445)
            self.frame(start+.29)
        self.assertEqual(self.pointer.trace, [
            ("shift", True), ("left", True), "move", ("left", False), ("shift", False),
            ("shift", True), ("middle", True), "move", ("middle", False), ("shift", False)])

    def test_short_tap_and_unstable_contact(self):
        self.frame(.04, "index", (12,))
        self.frame(.08, "index")
        self.frame(.12)
        self.config["Finger modifiers"] = {"ring":"ctrl", "pinky":"shift"}
        self.pipeline = Pipeline("mouse", self.config)
        self.frame(.14)
        self.frame(.16, "middle", (16,20))
        self.frame(.20, "middle", (16,20))
        self.frame(.24)
        self.assertEqual(self.pointer.trace, [("click","left"), ("ctrl",True), ("shift",True),
                                              ("click","right"), ("shift",False), ("ctrl",False)])

    def test_middle_first_and_last_without_extra_right_click(self):
        self.frame(.04, "middle")
        self.frame(.08, "middle")
        self.frame(.12, "index", (12,))
        self.frame(.16, "index", (12,))
        self.frame(.20, "middle")
        self.frame(.24, "middle")
        self.frame(.28)
        self.assertEqual(self.pointer.trace, [("shift",True), ("click","left"), ("shift",False)])
        self.frame(.32, "middle")
        self.frame(.36, "middle")
        self.frame(.40)
        self.assertEqual(self.pointer.trace[-1], ("click","right"))

    def test_extended_pinky_is_plain_click(self):
        self.frame(.04, "index", raised=(20,))
        self.frame(.08, "index", raised=(20,))
        self.frame(.12)
        self.assertEqual(self.pointer.trace, [("click", "left")])

    def test_scroll_does_not_press_keys(self):
        self.frame(.04, "index", (12,))
        self.frame(.08, "index", (12,))
        self.frame(.12, "index", (12,), right="index")
        self.frame(.18, "index", (12,), right="index")
        self.frame(.22)
        self.assertFalse(self.pointer.trace)

    def test_invalid_mapping(self):
        for mapping in ([], {"thumb":"shift"}, {"ring":"enter"}):
            with self.assertRaises(ValueError):
                Bindings.load({"Finger modifiers":mapping})
