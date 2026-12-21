import unittest
from unittest.mock import Mock, ANY, call

from hand_control.accessibility.drag import DragLatch
from hand_control.core.state import StateManager
from hand_control.desktop.pointers.base import Pointer
from hand_control.desktop.pointers.desktop import DesktopPointer
from hand_control.desktop.pointers.linux import LinuxPointer
from hand_control.modes import Mouse
from tests.unit import test_modes


class MiddleDragTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.mode = Mouse({"Left hand":{"Thumb to ring":"Middle click"}}, clock=lambda:self.now)
        self.manager = StateManager()
        self.latch = DragLatch()
        self.pointer = DesktopPointer.__new__(DesktopPointer)
        Pointer.__init__(self.pointer)
        self.pointer.mouse = Mock()
        self.pointer.buttons = Mock(middle="middle", left="left")
        self.frame(None)

    def frame(self, finger="ring", x=350, missing=False, elapsed=.05):
        self.now += elapsed
        hand = test_modes.MouseTests.hand
        hands = {"Right": hand(x=x)}
        if not missing:
            hands["Left"] = hand(finger, x=130)
        event = self.manager.resolve(self.mode, hands, self.mode.update(hands))
        output = self.latch.update(event, self.now, True, bool(hands), .25)
        self.pointer.emit(output)
        return output

    def test_hold_and_move_with_no_extra_click_or_sticky_left_drag(self):
        self.frame()
        self.assertEqual(self.frame(elapsed=.18), {"hold":"middle"})
        self.assertEqual(self.mode.feedback, "MIDDLE HELD")
        self.assertIn("move", self.frame(x=390))
        self.assertEqual(self.frame(missing=True), {"hold":"middle"})
        self.assertEqual(self.frame(), {"hold":"middle"})
        for _ in range(12):
            self.frame()
        self.frame(None)
        self.assertEqual(self.pointer.mouse.method_calls, [
            call.press("middle"), call.move(ANY, 0), call.release("middle")])
        self.assertFalse(self.latch.latched)

    def test_short_pinch_is_a_single_click(self):
        self.frame()
        self.frame()
        self.assertEqual(self.frame(None), {"click":"middle"})
        self.pointer.mouse.press.assert_not_called()
        self.pointer.mouse.click.assert_called_once_with("middle")

    def test_lost_hand_releases_middle_button(self):
        self.frame()
        self.frame(elapsed=.2)
        self.frame(missing=True)
        self.frame(missing=True, elapsed=.3)
        self.pointer.mouse.release.assert_called_once_with("middle")

    def test_custom_middle_hold_uses_pointer_hand(self):
        rule = {"Left":"Ring pinch", "Right":"", "Motion":"No movement",
                "Threshold":.8, "Action":"Middle click", "Activation":"Hold"}
        self.mode = Mouse({"Gestures":[rule]}, clock=lambda:self.now)
        self.frame(None)
        self.frame()
        self.assertEqual(self.frame(), {"hold":"middle"})
        self.assertIn("move", self.frame(x=400))
        self.assertEqual(self.frame(missing=True), {"hold":"middle"})
        self.frame(None)
        self.pointer.mouse.release.assert_called_once_with("middle")

    def test_linux_pause_releases_once_and_requires_separation(self):
        pointer = LinuxPointer.__new__(LinuxPointer)
        Pointer.__init__(pointer)
        pointer.codes = Mock(EV_KEY=1, BTN_MIDDLE=274)
        pointer.device = Mock()
        pointer.emit({"hold":"middle"})
        pointer.emit({"hold":"middle"})
        pointer.pause()
        pointer.emit({"hold":"middle"})
        pointer.emit({})
        self.assertEqual(pointer.device.write.call_args_list, [call(1,274,1), call(1,274,0)])
