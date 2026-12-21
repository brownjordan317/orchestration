import unittest
from hand_control.modes import Mouse, MODES
from tests.unit import test_modes


class EditedGestureTests(unittest.TestCase):
    hand = staticmethod(test_modes.MouseTests.hand)
    palm = staticmethod(test_modes.MouseTests.palm)
    rule = {"Left":"Open palm", "Right":"One finger", "Motion":"No movement",
            "Threshold":.8, "Action":"Move pointer"}

    def test_pointer_needs_added_hand_and_tracks_continuously(self):
        mouse = Mouse({"Pointer poses":{"Move pointer":"Disabled"}, "Gestures":[self.rule]})
        for x in (230, 255, 280):
            self.assertEqual(mouse.update({"Right": self.hand(x=x)}), {})
        for x in (300, 320, 340, 360):
            event = mouse.update({"Left": self.palm(100), "Right": self.hand(x=x)})
        self.assertIn("move", event)
        self.assertEqual(mouse.update({"Right":self.hand(x=400)}), {})

    def test_one_hand_pinch_ignores_unassigned_hand(self):
        rule = self.rule | {"Left":"Ring pinch", "Right":"", "Action":"Mute"}
        mouse = Mouse({"Gestures":[rule]})
        mouse.update({"Left":self.hand()})
        self.assertEqual(mouse.update({"Left":self.hand("ring")}), {})
        self.assertEqual(mouse.update({"Left":self.hand("ring"), "Right":self.palm(400)}), {"shortcut":"mute"})
        self.assertEqual(mouse.update({"Left":self.hand("ring")}), {})
        self.assertEqual(mouse.update({"Left":self.hand()}), {})

    def test_two_hand_swipe_is_local_to_its_mode(self):
        rule = self.rule | {"Right":"Two fingers", "Motion":"Swipe left", "Action":"Mute"}
        cfg = {"Mode shortcuts":{"media":{"2 fingers left":"Disabled"}}, "Mode gestures":{"media":[rule]}}
        now = 0
        media = MODES["media"](cfg, clock=lambda: now)
        for both in (False, True):
            media.reset()
            events = []
            for x in (450, 400, 350, 300):
                now += .05
                right = self.hand(x=x)
                right[12] = right[8]
                hands = {"Right":right}
                if both:
                    hands["Left"] = self.palm(110)
                event = media.update(hands)
                if event:
                    events.append(event)
            self.assertEqual(events, [{"shortcut":"mute"}] if both else [])
        self.assertFalse(Mouse(cfg).custom.rules)

    def test_opposite_swipe_preserved_after_single_direction_edit(self):
        rule = self.rule | {"Left":"", "Right":"Two fingers", "Motion":"Swipe left", "Action":"Mute"}
        for direction, expected in ((-1, {"shortcut":"mute"}), (1, {"navigate":"forward"})):
            now = 0
            m = Mouse({"Swipes":{"2 fingers left":"Disabled"}, "Gestures":[rule]}, clock=lambda: now)
            events = []
            for x in (0, 48, 98, 151):
                now += .05
                right = self.hand(x=300+direction*x)
                right[12] = right[8]
                event = m.update({"Right":right})
                if event:
                    events.append(event)
            self.assertEqual(events, [expected])

    def test_conflicts_with_swipe_and_pointer(self):
        for rule in (self.rule | {"Left":""}, self.rule | {"Left":"", "Right":"Two fingers",
                      "Action":"Mute", "Motion":"Swipe left"}):
            with self.assertRaises(ValueError):
                Mouse({"Gestures":[rule]})

    def test_height_scroll_continues_until_level(self):
        now = 0
        rule = self.rule | {"Left":"Ring pinch", "Right":"Ring pinch", "Motion":"Right higher",
                            "Action":"Scroll up", "Threshold":.3}
        mouse = Mouse({"Gestures":[rule]}, clock=lambda: now)
        mouse.update({"Left":self.hand(), "Right":self.hand(x=400)})
        for i in range(6):
            now += .08
            event = mouse.update({"Left":self.hand("ring"), "Right":self.hand("ring", x=400, y=80)})
        self.assertGreater(event["scroll"], 0)
        self.assertEqual(mouse.update({"Left":self.hand("ring"), "Right":self.hand("ring", x=400)}), {})
