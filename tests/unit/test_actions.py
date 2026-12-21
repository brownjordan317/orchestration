import unittest
from unittest.mock import MagicMock, call

from hand_control.actions.shortcuts import Shortcuts
from hand_control.core.evaluation import Evaluation
from hand_control.core.pipeline import Pipeline
from tests.unit import test_pipeline


class ActionTests(unittest.TestCase):
    def test_command_remapping_and_validation(self):
        config = {"Mode shortcuts": {"presentation": {"2 fingers right": "last slide"}}}
        pipeline = Pipeline("presentation", config)
        for i in range(4):
            d = test_pipeline.PipelineTests.detection(x=150+i*50)
            d["points"][12] = d["points"][8]
            event = pipeline.process([d], i*.04)[1]
        self.assertEqual(event["shortcut"], "last slide")
        config["Mode shortcuts"]["presentation"]["2 fingers right"] = "unknown"
        with self.assertRaises(ValueError):
            Pipeline("presentation", config)

    def test_desktop_shortcuts(self):
        for action, keys in Shortcuts.KEYS.items():
            keyboard = MagicMock()
            Shortcuts.desktop(keyboard, {k:k for k in keys}, action, False)
            keyboard.tap.assert_called_once_with(keys[-1])
            self.assertEqual(keyboard.pressed.call_args_list, [call(k) for k in keys[:-1]])

    def test_linux_releases_modifiers(self):
        device, codes = MagicMock(), MagicMock()
        Shortcuts.linux(device, codes, "previous tab")
        sequence = [codes.KEY_LEFTCTRL, codes.KEY_LEFTSHIFT, codes.KEY_TAB]
        self.assertEqual(device.write.call_args_list,
                         [call(codes.EV_KEY, key, 1) for key in sequence] +
                         [call(codes.EV_KEY, key, 0) for key in reversed(sequence)])

    def test_unlabeled_data_is_not_scored(self):
        e = Evaluation()
        e.add(0, 0., {"move": [9, 0]}, "Pointing", 1, None)
        self.assertIsNone(e.result()["accuracy"])
        self.assertIsNone(e.result()["unintended_per_hour"])
        self.assertIsNone(e.result()["stationary_rms_step_px"])

    def test_labeled_accuracy_jitter_and_false_activations(self):
        e = Evaluation()
        for i, event in enumerate(({}, {"hold":"left"}, {"hold":"left"}, {})):
            e.add(i, i*.1, event, "Idle", 1, "idle")
        e.add(4, .4, {"move":[1, 0]}, "Pointing", 2, "stationary")
        result = e.result()
        self.assertEqual(result["accuracy"], .5)
        self.assertEqual(result["unintended_action_starts"], 1)
        self.assertEqual(result["stationary_rms_step_px"], 2)
