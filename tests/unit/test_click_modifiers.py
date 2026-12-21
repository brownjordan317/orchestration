import unittest
from unittest.mock import Mock, call

from hand_control.actions.modifiers import ClickModifiers
from hand_control.core.pipeline import Pipeline
from hand_control.desktop.pointers.base import Pointer
from hand_control.desktop.pointers.linux import LinuxPointer
from hand_control.modes.mouse.bindings import Bindings
from tests.unit import test_pipeline


class TracePointer(Pointer):
    def __init__(self):
        super().__init__()
        self.trace = []

    def set_modifier(self, key, pressed):
        self.trace.append((key, pressed))

    def set_button(self, button, pressed):
        self.trace.append((button, pressed))

    def dispatch(self, event):
        if "click" in event:
            self.trace.append(("click", event["click"]))
        if "move" in event:
            self.trace.append("move")


class ClickModifierTests(unittest.TestCase):
    def setUp(self):
        self.pointer = TracePointer()
        self.pipeline = Pipeline("mouse", {
            "Left hand":{"Thumb to ring":"Middle click", "Thumb to index":"Left click"},
            "Both hands":{"Left thumb to index + Right thumb to index":"Scroll"},
            "Click modifiers":{"Left.ring":["shift"], "Left.index":["ctrl", "shift"]},
        })
        self.frame(0)

    def frame(self, now, left=None, right=None, x=400, hide=False):
        detect = test_pipeline.PipelineTests.detection
        hands = [detect("Right", x, finger=right)]
        if not hide:
            hands.append(detect("Left", 150, finger=left))
        event = self.pipeline.process(hands, now)[1]
        self.pointer.emit(event)
        return event

    def test_tap_presses_and_releases_in_order(self):
        self.frame(.04, "index")
        self.frame(.08, "index")
        self.frame(.12)
        self.assertEqual(self.pointer.trace, [("ctrl", True), ("shift", True), ("click", "left"),
                                              ("shift", False), ("ctrl", False)])

    def test_middle_drag_and_tracking_loss(self):
        self.frame(.04, "ring")
        self.frame(.20, "ring")
        self.frame(.24, "ring", x=430)
        self.frame(.28, hide=True)
        self.frame(.56, hide=True)
        self.assertEqual(self.pointer.trace, [("shift", True), ("middle", True), "move",
                                              ("middle", False), ("shift", False)])

    def test_double_pinch_does_not_press_modifiers(self):
        self.frame(.02, "index")
        for now in (.04,.08,.24,.34):
            self.frame(now, "index", "index")
        self.assertTrue(self.pipeline.mode.scrolling)
        self.assertFalse(self.pointer.trace)

    def test_custom_click_and_pause(self):
        rule = {"Left":"Ring pinch", "Right":"", "Motion":"No movement",
                "Threshold":.8, "Action":"Left click"}
        cfg = {"Gestures":[rule]}
        ClickModifiers.save(cfg, None, rule, ["alt","cmd"])
        self.pipeline = Pipeline("mouse", cfg)
        self.frame(0)
        self.frame(.04, "ring")
        self.frame(.08, "ring")
        self.pointer.pause()
        self.frame(.12, "ring")
        self.pointer.close()
        self.assertEqual(self.pointer.trace, [("alt", True), ("cmd", True), ("left", True),
                                              ("left", False), ("cmd", False), ("alt", False)])

    def test_shift_middle_then_shift_left_with_shared_right_pinch(self):
        config = {"Gestures": [], "Left hand": {"Thumb to ring":"Middle click", "Thumb to index":"Left click"}}
        for finger, button in (("Ring", "Middle"), ("Index", "Left")):
            rule = {"Left":finger+" pinch", "Right":"Ring pinch", "Motion":"No movement",
                    "Threshold":.8, "Action":button+" click"}
            config["Gestures"].append(rule)
            ClickModifiers.save(config, None, rule, ["shift"])
        self.pipeline = Pipeline("mouse", config)
        self.frame(0)
        self.frame(.04, None, "ring")
        for start, finger in ((.08, "ring"), (.28, "index")):
            self.frame(start, finger, "ring")
            self.frame(start+.04, finger, "ring")
            self.frame(start+.08, finger, "ring", x=435)
            self.frame(start+.12, None, "ring")
        self.frame(.48)
        self.assertEqual(self.pointer.trace, [
            ("shift", True), ("middle", True), "move", ("middle", False), ("shift", False),
            ("shift", True), ("left", True), "move", ("left", False), ("shift", False)])

    def test_steer_during_key_hold_and_modified_drag(self):
        for right, action in (("index", "Hold Control"), (None, "Hold Control"),
                              ("index", "Left click")):
            with self.subTest(right=right, action=action):
                rule = {"Left":"Ring pinch", "Right":"Index pinch" if right else "",
                        "Motion":"No movement", "Threshold":.8, "Action":action}
                cfg = {"Gestures":[rule]}
                ClickModifiers.save(cfg, None, rule, ["ctrl"])
                self.pipeline = Pipeline("mouse", cfg)
                self.pointer = TracePointer()
                self.frame(0)
                self.frame(.04, "ring", right)
                self.frame(.08, "ring", right)
                for i in range(1, 4):
                    event = self.frame(.08+i*.04, "ring", right, x=400+i*25)
                    self.assertGreater(event["move"][0], 0)
                self.frame(.24)
                down = [("left", True)] if action == "Left click" else []
                up = [("left", False)] if down else []
                self.assertEqual(self.pointer.trace, [("ctrl", True)] + down + ["move"]*3
                                 + up + [("ctrl", False)])

    def test_key_only_hold_gap_release_and_pause(self):
        rule = {"Left":"Ring pinch", "Right":"Index pinch", "Motion":"No movement",
                "Threshold":.8, "Action":"Hold Shift"}
        self.pipeline = Pipeline("mouse", {"Gestures":[rule]})
        self.frame(0)
        for now in (.04, .08, .12):
            self.frame(now, "ring", "index")
        self.assertTrue(self.pointer.held)
        self.frame(.16, right="index", hide=True)
        self.frame(.20, "ring", "index")
        self.assertEqual(self.pointer.trace, [("shift", True)])
        self.frame(.24, "ring", None)
        self.assertFalse(self.pointer.held)
        self.assertEqual(self.pointer.trace, [("shift", True), ("shift", False)])
        self.frame(.28)
        self.frame(.32, "ring", "index")
        self.frame(.36, "ring", "index")
        self.frame(.40, right="index", hide=True)
        self.frame(.72, right="index", hide=True)
        self.assertEqual(self.pointer.trace, [("shift", True), ("shift", False)] * 2)
        self.pointer.emit({"key_hold":"ctrl"})
        self.pointer.pause()
        self.pointer.emit({"key_hold":"ctrl"})
        self.assertFalse(self.pointer.held)
        self.assertEqual(self.pointer.trace[-2:], [("ctrl", True), ("ctrl", False)])

    def test_linux_control_click(self):
        pointer = LinuxPointer.__new__(LinuxPointer)
        Pointer.__init__(pointer)
        pointer.codes = Mock(EV_KEY=1, KEY_LEFTCTRL=29)
        pointer.keyboard = Mock()
        pointer.device = Mock()
        pointer.buttons = {"right":273}
        pointer.emit({"click":"right","modifiers":["ctrl"]})
        self.assertEqual(pointer.keyboard.write.call_args_list,[call(1,29,1),call(1,29,0)])
        self.assertEqual(pointer.device.write.call_args_list,[call(1,273,1),call(1,273,0)])

    def test_failure_releases_modifiers(self):
        self.pointer.dispatch = Mock(side_effect=OSError("disconnected"))
        with self.assertRaises(OSError):
            self.pointer.emit({"hold":"middle","modifiers":["shift"]})
        self.assertEqual(self.pointer.trace[-2:], [("middle",False),("shift",False)])

    def test_invalid_keys(self):
        for keys in (["ctrl","ctrl"],["delete"],"shift"):
            with self.assertRaises(ValueError):
                Bindings.load({"Click modifiers":{"Left.index":keys}})
