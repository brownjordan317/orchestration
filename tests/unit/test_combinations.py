import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from hand_control.core.pipeline import Pipeline
from hand_control.core.recording import Recording, Replay
from hand_control.modes.mouse.bindings import Bindings
from hand_control.paths import BINDINGS
from tests.unit import test_modes


class CombinationTests(unittest.TestCase):
    RULE = {"Left": "Ring pinch", "Right": "Ring pinch", "Motion": "Pull apart",
            "Threshold": .8, "Action": "Play pause"}

    def setup_rules(self, *rules):
        self.config = json.loads(BINDINGS.read_text())
        self.config["Gestures"] = list(rules or [self.RULE])
        self.p = Pipeline("mouse", self.config)
        self.time = 0
        self.frame(None, None)

    def frame(self, left="ring", right="ring", x=410, y=200, hide=None):
        self.time += .04
        self.detections = []
        for side, finger, px, py in (("Left", left, 150, 200), ("Right", right, x, y)):
            if side != hide:
                hand = test_modes.MouseTests.hand(finger, px, py)
                self.detections.append({"side":side, "score":.99, "points":[(*pt, 0) for pt in hand]})
        event = self.p.process(self.detections, self.time)[1]
        return {k:v for k,v in event.items() if k != "feedback"}

    def test_pull_apart_once_then_consume_release(self):
        self.setup_rules()
        self.assertEqual(self.frame(), {})
        self.assertEqual(self.frame(x=460), {})
        self.assertEqual(self.frame(x=510), {"shortcut":"play pause"})
        self.assertEqual(self.frame(x=560), {})
        self.assertEqual(self.frame(right=None), {})
        self.assertEqual(self.frame(right=None), {})
        self.assertEqual(self.frame(None, None), {})
        self.frame()
        self.assertEqual(self.frame(x=510), {"shortcut":"play pause"})

    def test_ring_index_shortcut_preserves_middle_click(self):
        self.setup_rules(self.RULE | {"Right":"Index pinch", "Motion":"No movement", "Action":"Hold Control"})
        for first in ((None, "index"), ("ring", None)):
            for _ in range(2):
                self.assertEqual(self.frame(*first), {})
            self.assertEqual(self.frame("ring", "index"), {})
            self.assertEqual(self.frame("ring", "index"), {"key_hold":"ctrl"})
            self.assertEqual(self.frame("ring", "index"), {"key_hold":"ctrl"})
            self.assertEqual(self.frame(*first), {})
            self.assertEqual(self.frame(None, None), {})
        self.frame("ring", None)
        self.frame("ring", None)
        self.assertEqual(self.frame(None, None), {"click":"middle"})

    def test_opposite_direction_and_click(self):
        self.setup_rules(self.RULE, self.RULE | {"Motion":"Bring together", "Action":"Right click"})
        self.frame()
        self.assertEqual(self.frame(x=310), {"click":"right"})
        self.assertEqual(self.frame(x=460), {})

    def test_point_and_pinch_height(self):
        self.setup_rules(self.RULE | {"Right":"Point", "Motion":"Right higher", "Action":"Mute"})
        self.frame(right=None)
        self.assertEqual(self.frame(right=None, y=100), {"shortcut":"mute"})

    def test_twist(self):
        self.setup_rules(self.RULE | {"Motion":"Turn clockwise", "Threshold":20})
        self.frame()
        self.assertEqual(self.frame(y=320), {"shortcut":"play pause"})

    def test_no_movement_needs_two_samples(self):
        self.setup_rules(self.RULE | {"Motion":"No movement"})
        self.assertEqual(self.frame(), {})
        self.assertEqual(self.frame(), {"shortcut":"play pause"})
        self.assertEqual(self.frame(), {})

    def test_reanchor_after_gap(self):
        self.setup_rules()
        self.frame()
        self.frame(hide="Right")
        self.assertEqual(self.frame(x=510), {})
        self.assertEqual(self.frame(x=530), {})
        self.assertEqual(self.frame(x=600), {"shortcut":"play pause"})

    def test_right_hand_preparation_is_quiet(self):
        self.setup_rules()
        self.assertEqual(self.frame(None, "ring"), {})
        self.assertEqual(self.frame(None, "ring", x=460), {})
        self.assertEqual(self.frame(x=460), {})
        self.assertEqual(self.frame(x=550), {"shortcut":"play pause"})

    def test_conflicts(self):
        default = json.loads(BINDINGS.read_text())
        for change in ({"Left":"Index pinch", "Right":"Index pinch"},
                       {"Left":"Middle pinch", "Right":"Middle pinch"},
                       {"Left":"Pinky pinch"}, {"Left":"Index pinch", "Right":"Point"},
                       {"Left":"", "Right":"Point"}, {"Threshold":0},
                       {"Action":"invalid"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                Bindings.load(default | {"Gestures":[self.RULE | change]})
        for motion in ("Pull apart", "No movement"):
            with self.assertRaises(ValueError):
                Bindings.load(default | {"Gestures":[self.RULE, self.RULE | {"Motion":motion}]})

    def test_replay(self):
        self.setup_rules()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"gesture.jsonl"
            rec = Recording(path)
            try:
                for finger,x in ((None,410), ("ring",410), ("ring",450), ("ring",510), (None,510)):
                    self.frame(finger, finger, x)
                    tracker = SimpleNamespace(pipeline=self.p, inference_ms=10, detections=self.detections)
                    rec.append(tracker, {}, 15, False, 3)
            finally:
                rec.close()
            events = [e["shortcut"] for _,_,e,_ in Replay(path).frames() if "shortcut" in e]
            self.assertEqual(events, ["play pause"])
