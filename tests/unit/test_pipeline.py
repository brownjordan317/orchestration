import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from hand_control.core.calibration import Calibration
from hand_control.core.configuration import Configuration
from hand_control.core.metrics import Metrics
from hand_control.core.pipeline import Pipeline
from hand_control.core.recording import Recording, Replay
from hand_control.core.state import State, StateManager
from hand_control.tracking.identity import Identity
from hand_control.tracking.filtering.cursor import CursorFilter
from hand_control.gestures.comfort import Comfort
from hand_control.paths import BINDINGS
from tests.unit import test_modes


class PipelineTests(unittest.TestCase):
    @staticmethod
    def detection(side="Right", x=300, score=.99, finger=None):
        hand = test_modes.MouseTests.hand(finger, x=x)
        return {"side": side, "score": score, "points": [(a, b, 0.) for a, b in hand]}

    def test_identity_reordered_and_crossing(self):
        identity = Identity()
        for i in range(8):
            a, b = 150+i*42, 450-i*42
            frames = [self.detection("Left", a), self.detection("Right", b)]
            if i == 3:
                frames[0]["side"] = "Right"
            hands = identity.assign(frames[::-1] if i%2 else frames, i*.04)
            self.assertEqual(hands["Left"][0][0], a)
            self.assertEqual(hands["Right"][0][0], b)

    def test_uncertain_or_ambiguous_detections(self):
        identity = Identity()
        for frames in ([self.detection(score=.52)], [self.detection(), self.detection(x=450)]):
            self.assertEqual(identity.assign(frames, .02), {})
            self.assertTrue(identity.uncertain)

    def test_state_gates_conflicting_actions_and_release(self):
        s = StateManager()
        mode = SimpleNamespace(pad=SimpleNamespace(fingers=()), scrolling=True)
        self.assertEqual(s.resolve(mode, {"Right": []}, {"scroll": 1, "move": [1, 2]}), {"scroll": 1})
        self.assertEqual(s.state, State.SCROLL)
        mode.scrolling = False
        self.assertEqual(s.resolve(mode, {"Left": []}, {"hold": "left"}), {})
        self.assertEqual(s.state, State.IDLE)
        s.resolve(mode, {"Left": []}, {"hold": "left"})
        self.assertEqual(s.resolve(mode, {"Left": []}, {"click": "left"}), {})
        self.assertFalse(s.holding)

    def test_inference_to_drag_to_occlusion(self):
        p = Pipeline("mouse")
        opened = self.detection("Left", 100)
        closed = self.detection("Left", 100, finger="index")
        p.process([opened], 1.)
        p.process([closed], 1.04)
        self.assertEqual(p.process([closed], 1.08)[1]["hold"], "left")
        self.assertEqual(p.process([], 1.1)[1]["hold"], "left")
        self.assertEqual(p.manager.state, State.GAP)
        self.assertNotIn("hold", p.process([], 1.38)[1])

    def test_prediction_bound_and_smoothing(self):
        f = CursorFilter(Comfort())
        f.apply((100, 0), 0, .016)
        small = f.apply((102, 0), 5, .016)
        self.assertTrue(100 < small[0] < 102)
        fast = f.apply((180, 0), 900, .016)
        self.assertGreater(fast[0], f.position[0])
        self.assertLessEqual(fast[0]-f.position[0], 6.001)

    def test_modes_emit_only_shortcuts(self):
        for mode, target in (("media", "next track"), ("presentation", "next slide"), ("navigation", "forward")):
            p = Pipeline(mode)
            for i in range(4):
                d = self.detection(x=150+50*i)
                d["points"][12] = d["points"][8]
                event = p.process([d], i*.04)[1]
            self.assertEqual(event["shortcut"], target)
            self.assertEqual(p.manager.state, State.COMMAND)

    def test_replay_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"capture.jsonl"
            p = Pipeline("mouse", json.loads(BINDINGS.read_text()))
            tracker = SimpleNamespace(pipeline=p, inference_ms=15)
            rec = Recording(path)
            try:
                for i in range(10):
                    tracker.detections = [self.detection(x=100+i*7)]
                    hands, event = p.process(tracker.detections, i*.03)
                    rec.append(tracker, event, 25, False, 3)
            finally:
                rec.close()
            self.assertNotIn("image", path.read_text())
            result = list(Replay(path).frames())
            self.assertEqual(len(result), 10)
            for row, hands, event, state in result:
                self.assertEqual(row["event"], event)
                self.assertEqual(row["state"], state)
            self.assertTrue(any("move" in row[2] for row in result))

    def test_profile_reload_and_invalid_edit(self):
        with tempfile.TemporaryDirectory() as folder:
            b, a = Path(folder)/"b.json", Path(folder)/"a.json"
            b.write_text(BINDINGS.read_text())
            a.write_text('{"demo":{"mode":"media","gain":2}}')
            with unittest.mock.patch("hand_control.core.configuration.Foreground.current", return_value=""):
                c = Configuration(bindings=b, profiles=a)
            c.foreground.current = Mock(return_value="demo")
            self.assertTrue(c.poll(True))
            self.assertEqual((c.mode, c.gain), ("media", 2))
            b.write_text("{")
            self.assertFalse(c.poll(True))
            self.assertTrue(c.error)
            self.assertEqual(c.mode, "media")
            Configuration.write(b, json.loads(BINDINGS.read_text()))
            c.foreground.current = Mock(return_value="other")
            self.assertTrue(c.poll(True))
            self.assertEqual(c.mode, "mouse")

    def test_calibration(self):
        c = Calibration()
        for side, finger, x in (("Left", None, 300), ("Left", "index", 300), ("Right", None, 300),
                                ("Right", None, 100), ("Right", None, 540)):
            for _ in range(24):
                complete = c.add({side: self.detection(side, x, finger=finger)["points"]})
            self.assertTrue(complete)
        values, gain = c.result()
        self.assertLess(values["Pinch contact"], values["Pinch release"])
        self.assertTrue(1 <= gain <= 8)

    def test_metrics(self):
        m = Metrics()
        for i in range(11):
            m.add(i*.05-.021, 14, {}, 3 <= i < 5, i*.05)
        result = m.summary()
        self.assertEqual((result["fps"], result["p95_ms"], result["gap_ms"]), (20, 21, 100))
