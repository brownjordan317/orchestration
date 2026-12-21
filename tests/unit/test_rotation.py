import unittest
from unittest.mock import MagicMock, Mock, patch

from hand_control.actions.rotation import Rotation
from hand_control.actions.shortcuts import Shortcuts
from hand_control.modes.mouse.bindings import Bindings


class RotationTests(unittest.TestCase):
    def setUp(self):
        self.focus = Mock()
        self.turn = {"shortcut": "rotate right", "feedback": "ROTATE"}

    @patch("hand_control.actions.rotation.sys.platform", "darwin")
    def test_live_focus_change_and_unknown_app(self):
        router = Rotation({}, self.focus)
        self.focus.current.side_effect = ["com.apple.Preview", "com.apple.Safari", "", "com.apple.Maps",
                                          "org.blenderfoundation.blender"]
        self.assertEqual(router.route(self.turn)["rotation_keys"], ("cmd", "r"))
        for _ in range(2):
            self.assertEqual(set(router.route(self.turn)), {"feedback"})
        self.assertEqual(router.route(self.turn)["rotation_keys"], ("alt", "right"))
        self.assertEqual(router.route(self.turn)["rotation_keys"], ("num6",))
        self.assertNotIn("rotation_keys", self.turn)

    @patch("hand_control.actions.rotation.sys.platform", "linux")
    def test_linux_defaults(self):
        router = Rotation({}, self.focus)
        self.focus.current.side_effect = ["evince", "EOG", "Firefox", ""]
        left = {"shortcut":"rotate left"}
        self.assertEqual(router.route(left)["rotation_keys"], ("ctrl", "left"))
        self.assertEqual(router.route(left)["rotation_keys"], ("ctrl", "shift", "r"))
        for _ in range(2):
            self.assertNotIn("shortcut", router.route(left))

    def test_removed_apps_stay_off_and_zoom_is_independent(self):
        router = Rotation({"App rotation":{}}, self.focus)
        self.focus.current.return_value = "com.apple.Preview"
        for event in ({"shortcut":"zoom in"}, {"scroll":1}, {"hold":"left"}):
            self.assertIs(router.route(event), event)
        self.focus.current.assert_not_called()
        self.assertNotIn("shortcut", router.route(self.turn))

    def test_custom_shortcuts_and_validation(self):
        config = {"App rotation":{"Viewer":["Shift+[", "Ctrl+Alt+]"]}}
        Bindings.load(config)
        self.focus.current.return_value = "viewer"
        self.assertEqual(Rotation(config, self.focus).route(self.turn)["rotation_keys"], ("ctrl","alt","]"))
        for invalid in ({"*":["A","B"]}, {"viewer":["A","A"]}, {"viewer":["Ctrl+Enter","B"]},
                        {"app":["A","B"],"APP":["X","Y"]}, {"app":["A"]}, []):
            with self.assertRaises(ValueError):
                Bindings.load({"App rotation":invalid})

    def test_backends_never_use_global_rotation_keys(self):
        keyboard, device, codes = MagicMock(), MagicMock(), MagicMock()
        Shortcuts.desktop(keyboard, {}, "rotate right", True)
        Shortcuts.linux(device, codes, "rotate left")
        keyboard.tap.assert_not_called()
        device.write.assert_not_called()
        Shortcuts.desktop(keyboard, {"alt":"option", "right":"right"}, "rotate right", True, ("alt","right"))
        keyboard.pressed.assert_called_once_with("option")
        keyboard.tap.assert_called_once_with("right")
        Shortcuts.linux(device, codes, "rotate left", ("num4",))
        device.write.assert_any_call(codes.EV_KEY, codes.KEY_KP4, 1)
        device.write.assert_any_call(codes.EV_KEY, codes.KEY_KP4, 0)
