import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
from hand_control.accessibility.preferences import Preferences
from hand_control.accessibility.drag import DragLatch
from hand_control.accessibility.motor import MotorAssist
from hand_control.accessibility.training import PersonalGestures
from hand_control.accessibility.inputs.router import InputRouter
from hand_control.accessibility.safety import Safety
from hand_control.accessibility.targets import TargetAssist
from hand_control.core.backups import Backups
from hand_control.core.configuration import Configuration
from hand_control.core.calibration import Calibration
from hand_control.gestures.pinch import Pinch
from hand_control.gestures.combinations import Combinations
from hand_control.gestures.comfort import Comfort
from hand_control.modes import Mouse
from hand_control.paths import BINDINGS
from tests.unit import test_modes


class AccessTests(unittest.TestCase):
    hand = staticmethod(test_modes.MouseTests.hand)

    def setUp(self):
        self.default = json.loads(BINDINGS.read_text())
        self.p = Preferences.load({})

    def test_one_hand_both_sides(self):
        for side in ("Left","Right"):
            cfg = Preferences.setup(self.default, self.p | {"Hands":side})
            m = Mouse(cfg)
            self.assertEqual(m.cursor_hand,side)
            self.assertEqual(m.update({side:self.hand()}),{})
            self.assertIn("move",m.update({side:self.hand(x=240)}))
            m.update({side:self.hand("index")})
            self.assertEqual(m.update({side:self.hand("index")}),{"hold":"left"})
            self.assertEqual(m.update({side:self.hand()}),{})
            self.assertFalse(m.double_pinch)
            self.assertTrue(all(not r["Left" if side=="Right" else "Right"] for r in cfg["Gestures"]))

    def test_single_hand_swipe_scroll(self):
        cfg = Preferences.setup(self.default,self.p | {"Hands":"Right","Reach":"Small"})
        now = 0
        m = Mouse(cfg,clock=lambda:now)
        for y in (300,260,210):
            now += .05
            h = self.hand(y=y)
            h[12] = h[8]
            event = m.update({"Right":h})
        self.assertEqual(event,{"scroll":1})

    def test_pinch_free_and_exclusion(self):
        cfg = Preferences.setup(self.default,self.p | {"Hands":"Left","Contact":"No pinch","Ignored fingers":["Pinky"]})
        m = Mouse(cfg)
        self.assertEqual(len(Calibration(cfg).STEPS),3)
        self.assertTrue(all(s=="Left" for _,s in Calibration(cfg).STEPS))
        h = self.hand()
        h[12] = h[20] = h[8]
        self.assertEqual(m.pad.extended(h),(8,12))
        m.update({"Left":h})
        self.assertEqual(m.update({"Left":h}),{"hold":"left"})

    def test_alternate_contacts(self):
        for kind,indices in (("Thumb to knuckle",(4,6)),("Index to middle",(8,12))):
            detector = Pinch(Comfort(contact_type=kind))
            hand = self.hand()
            detector.update(hand)
            hand[indices[1]] = hand[indices[0]]
            self.assertEqual(detector.update(hand),"index")

    def test_axis_edge_and_click_guard(self):
        motor = MotorAssist(self.p | {"Axis":"Horizontal","Click guard":100,"Edge speed":300}, "Right")
        e = {"move":[3,4]}
        motor.apply(e,{"Right":self.hand()},1,True)
        self.assertEqual(e["move"],[3,0])
        e = {}
        motor.apply(e,{"Right":self.hand(x=400)},1.05,True)
        self.assertGreater(e["move"][0],0)
        e = {"move":[30,0],"hold":"left"}
        motor.apply(e,{"Right":self.hand(x=400)},1.1,True)
        self.assertNotIn("move",e)

    def test_drag_latch_and_loss(self):
        d = DragLatch()
        def send(now,down=False,visible=True):
            return d.update({"hold":"left"} if down else {},now,True,visible,.25)
        send(0,True)
        self.assertFalse(send(.15))
        send(1,True)
        self.assertIn("hold",send(1.5))
        self.assertNotIn("hold",send(1.7,True))
        self.assertNotIn("hold",send(1.8,True))
        send(2)
        send(3,True)
        send(3.55)
        send(3.6,False,False)
        self.assertNotIn("hold",send(4,False,False))

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            b,a = path/"bindings.json",path/"profiles.json"
            b.write_text(json.dumps(self.default))
            a.write_text("{}")
            config = Configuration(bindings=b,profiles=a)
            Backups.save(config)
            b.write_text("broken")
            recovered = Configuration(bindings=b,profiles=a)
            self.assertIn("backup",recovered.error)
            recovered.restore()
            self.assertEqual(json.loads(b.read_text()),self.default)

    def test_training(self):
        hands = [self.hand(x=100+10*i) for i in range(13)]
        sample = PersonalGestures.vector([PersonalGestures.feature(h) for h in hands])
        PersonalGestures.check(sample,[])
        with self.assertRaises(ValueError):
            PersonalGestures.check([0]*144,[])
        rules = [{"Hand":"Left","Action":"Mute","Examples":[sample]*3}]
        PersonalGestures.validate(rules)
        learner = PersonalGestures(rules)
        events = [learner.recognize({"Left":h},i*.1) for i,h in enumerate(hands)]
        self.assertEqual([e for e in events if e],[{"shortcut":"mute"}])

    def test_switch_and_pause(self):
        pause = Mock()
        router = InputRouter(self.p,pause)
        router.listen(True)
        router.keys.events.put("Left click")
        self.assertEqual(router.process(None,{"move":[4,4]})["click"],"left")
        router.keys.events.put("Pause")
        router.process(None,{})
        pause.assert_called_once()
        router.close()

    def test_delayed_cursor_updates_do_not_trigger_takeover(self):
        pointer = Mock(held=False, wait_for_release=False)
        safety = Safety(SimpleNamespace(active=True, pointer=pointer))
        self.addCleanup(safety.close)
        prefs = self.p | {"Mouse override":True}
        pointer.mouse.position = (100, 100)
        for i in range(25):
            pointer.mouse.position = (100 + 12*i, 100)
            self.assertTrue(safety.emit({"move":[12, 0]}, prefs, 1 + i*.04))
        pointer.pause.assert_not_called()
        pointer.mouse.position = (400, 180)
        self.assertFalse(safety.emit({"move":[12, 0]}, prefs, 2.1))
        pointer.pause.assert_called_once()
        self.assertTrue(safety.emit({}, prefs, 3.7))

    def test_mouse_override(self):
        r = SimpleNamespace(active=True,pointer=Mock(held=False))
        r.pointer.mouse.position = (50,50)
        s = Safety(r)
        try:
            p = self.p | {"Mouse override":True}
            s.emit({},p,1)
            r.pointer.mouse.position = (80,50)
            s.emit({"click":"left"},p,1.1)
            r.pointer.pause.assert_called_once()
            self.assertEqual(r.pointer.emit.call_count,1)
        finally:
            s.close()

    def test_target_assistance(self):
        a = TargetAssist()
        a.lookup = lambda x,y:(30,20)
        self.assertEqual(a.adjust((10,10),[5,0],30),[9,3])

    def test_repeat_and_rearm(self):
        now = 0
        r = {"Left":"Ring pinch","Right":"","Motion":"No movement","Action":"Mute","Activation":"Repeat","Repeat ms":250,"Threshold":.8}
        c = Combinations([r],Comfort(),lambda:now)
        hits = []
        for now in (0,.1,.2,.4,.5,.7):
            hits.append(c.update({"Left":self.hand("ring")},{"Left":"ring"}))
        self.assertEqual(len([h for h in hits if h]),3)
        r.update({"Motion":"Swipe right","Activation":"Once","Release":"Return to start","Threshold":.8})
        c = Combinations([r],Comfort(),lambda:now)
        hits = []
        for x in (100,220,230,100,220):
            now += .1
            hits.append(c.update({"Left":self.hand("ring",x=x)},{"Left":"ring"}))
        self.assertEqual(len([h for h in hits if h]),2)
