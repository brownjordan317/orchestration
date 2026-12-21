import unittest
from unittest.mock import ANY, Mock, call

from hand_control.desktop.pointers.base import Pointer
from hand_control.desktop.pointers.desktop import DesktopPointer
from hand_control.desktop.pointers.linux import LinuxPointer
from hand_control.modes import Mouse
from tests.unit import test_modes


class HoldTests(unittest.TestCase):
    def setUp(self):
        self.mode = Mouse()
        self.now = 0
        self.mode.scroller.clock = self.mode.gap.clock = lambda: self.now
        self.pointer = DesktopPointer.__new__(DesktopPointer)
        Pointer.__init__(self.pointer)
        self.pointer.mouse = Mock()
        self.pointer.buttons = Mock(left="left")

    def frame(self, pinch, x=200):
        self.now += .17
        hand = test_modes.MouseTests.hand
        event = self.mode.update({"Left": hand("index" if pinch else None),
                                  "Right": hand(x=x)})
        self.pointer.emit(event)

    def test_press_drag_release_once(self):
        self.frame(False)
        for _ in range(10):
            self.frame(True)
        self.frame(True, 240)
        self.frame(False, 240)
        self.pointer.close()
        self.assertEqual(self.pointer.mouse.method_calls, [
            call.press("left"), call.move(ANY, 0), call.release("left")])
        self.assertGreater(self.pointer.mouse.move.call_args.args[0], 0)

    def test_pause_requires_separation(self):
        self.frame(False)
        self.frame(True)
        self.frame(True)
        self.pointer.pause()
        self.frame(True)
        self.assertEqual(self.pointer.mouse.method_calls, [call.press("left"), call.release("left")])
        self.frame(False)
        self.frame(True)
        self.frame(True)
        self.pointer.close()
        self.assertEqual(self.pointer.mouse.release.call_count, 2)

    def test_brief_crossing_does_not_drop_drag_or_move_cursor(self):
        self.frame(False)
        self.frame(True)
        self.frame(True)
        hand = test_modes.MouseTests.hand
        for points in ({}, {"Right": hand(x=260)}):
            self.pointer.emit(self.mode.update(points))
        self.frame(True, 270)
        self.assertEqual(self.pointer.mouse.method_calls, [call.press("left")])
        self.frame(False, 270)
        self.pointer.mouse.release.assert_called_once_with("left")

    def test_tracking_loss_releases_after_grace(self):
        self.frame(False)
        self.frame(True)
        self.frame(True)
        self.pointer.emit(self.mode.update({}))
        self.pointer.mouse.release.assert_not_called()
        self.now += .26
        self.pointer.emit(self.mode.update({}))
        self.pointer.mouse.release.assert_called_once_with("left")
        self.frame(True)
        self.pointer.mouse.press.assert_called_once_with("left")

    def test_linux_tap(self):
        pointer = LinuxPointer.__new__(LinuxPointer)
        Pointer.__init__(pointer)
        pointer.device = Mock()
        pointer.codes = Mock(EV_KEY=1, BTN_LEFT=272)
        for event in ({"hold": "left"}, {"hold": "left"}, {}, {}):
            pointer.emit(event)
        self.assertEqual(pointer.device.write.call_args_list, [call(1, 272, 1), call(1, 272, 0)])
