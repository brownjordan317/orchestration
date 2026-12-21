import unittest
from hand_control.modes import Mouse
from hand_control.gestures.pinch import Pinch


class MouseTests(unittest.TestCase):
    def setUp(self):
        self.mouse = Mouse()

    @staticmethod
    def hand(finger=None, x=200, y=200):
        points = [(x, y)] * 21
        points[5], points[17] = (x-50, y), (x+50, y)
        points[4] = (x-80, y)
        points[0] = (x, y+95)
        points[8] = (x, y-80)
        if finger:
            points[Pinch.TIPS[finger]] = (x-70, y)
        return points

    def both(self, left=None, right=None, y=200):
        return self.mouse.update({"Left": self.hand(left, y=y), "Right": self.hand(right, y=y)})

    def test_only_right_moves_even_when_left_arrives_first(self):
        for x in (200, 250, 300):
            self.assertEqual(self.mouse.update({"Left": self.hand(x=x)}), {})
        self.assertEqual(self.both(), {})
        self.assertEqual(self.mouse.update({"Left": self.hand(x=300), "Right": self.hand()}), {})
        self.assertIn("move", self.mouse.update({"Right": self.hand(x=250)}))
        self.assertEqual(self.mouse.update({"Left": self.hand(x=320)}), {})
        self.assertEqual(self.mouse.update({"Right": self.hand(x=300)}), {})

    def test_left_click_survives_right_leaving(self):
        self.both()
        self.both("index")
        self.assertEqual(self.mouse.update({"Left": self.hand("index")}), {"hold": "left"})
        self.assertEqual(self.mouse.update({"Left": self.hand()}), {})

    def test_cursor_hand_setting(self):
        mouse = Mouse({"Cursor hand": "Left"})
        mouse.update({"Left": self.hand()})
        self.assertIn("move", mouse.update({"Left": self.hand(x=240)}))
        with self.assertRaisesRegex(ValueError, "Cursor hand"):
            Mouse({"Cursor hand": "Unknown"})

    @classmethod
    def palm(cls, x):
        points = cls.hand(x=x)
        points[0] = (x, 300)
        points[4] = (x-120, 180)
        for i, offset in zip(Pinch.TIPS.values(), (-50, -15, 15, 50)):
            points[i-2] = (x+offset, 150)
            points[i] = (x+offset, 90)
        return points

    def test_lift_cancels_unconfirmed_click_and_reanchors(self):
        self.mouse = Mouse({"Left hand": {"Thumb to index": "Left click"},
                            "Pointer poses": {"Reposition": "Open palm"}})
        for side in ("Left", "Right"):
            self.mouse.reset()
            self.mouse.update({side: self.hand()})
            self.mouse.update({side: self.hand("index")})
            for x in (200, 240, 280):
                self.assertEqual(self.mouse.update({side: self.palm(x)}), {"lifted": True})
            self.assertEqual(self.mouse.update({side: self.hand(x=280)}), {})
            event = self.mouse.update({side: self.hand(x=300)})
            self.assertEqual("move" in event, side == "Right")

    def test_open_palm_pinch_release(self):
        self.mouse = Mouse({"Left hand": {"Thumb to index": "Left click"},
                            "Pointer poses": {"Reposition": "Open palm"}})
        for side in ("Left", "Right"):
            self.mouse.reset()
            self.mouse.update({side: self.palm(200)})
            contact = [(*p, 0) for p in self.hand("index")]
            contact[8] = (135, 200, 18)
            for _ in range(3):
                held = self.mouse.update({side: contact})
            self.assertEqual(held.get("hold"), "left" if side == "Left" else None)
            expected = {} if side == "Left" else {"lifted": True}
            self.assertEqual(self.mouse.update({side: self.palm(200)}), expected)
            self.assertEqual(self.mouse.update({side: self.palm(250)}), {"lifted": True})

    def test_second_palm_does_not_block_driver(self):
        self.both()
        event = self.mouse.update({"Left": self.palm(400), "Right": self.hand(x=230)})
        self.assertIn("move", event)

    def test_buttons(self):
        for side in ("Left", "Right"):
            for finger, button in zip(("index", "middle", "ring"), ("left", "right", "middle")):
                self.mouse.update({side: self.hand()})
                for frame in range(4):
                    held = side == "Left" and button == "left" and frame > 0
                    self.assertEqual(self.mouse.update({side: self.hand(finger)}),
                                     {"hold": "left"} if held else {})
                expected = {"click": button} if side == "Left" and button != "left" else {}
                self.assertEqual(self.mouse.update({side: self.hand()}), expected)
                self.assertEqual(self.mouse.update({side: self.hand()}), {})

    def test_double_pinch_excludes_clicks_in_either_order(self):
        for left, right in (("index", None), (None, "index")):
            self.mouse.reset()
            self.both()
            for pair in [(left, right)]*3 + [("index", "index")]*4 + [(right, left)]*3:
                self.assertEqual(self.both(*pair), {})
            self.assertEqual(self.both(), {})
            self.assertFalse(self.mouse.scrolling)

    def test_quick_click_and_established_drag(self):
        now = 0
        self.mouse.scroller.clock = lambda: now
        self.both()
        self.both("index")
        self.both("index")
        self.assertEqual(self.both(), {"click": "left"})
        self.both("index")
        now = .2
        self.assertEqual(self.both("index"), {"hold": "left"})
        self.assertEqual(self.both("index", "index"), {"hold": "left"})
        self.assertFalse(self.mouse.scrolling)

    def test_left_entry_never_interrupts_pointing(self):
        self.mouse.update({"Right": self.hand()})
        for i, y in enumerate((310, 270, 200, 150, 90, 310)):
            event = self.mouse.update({"Left": self.hand(y=y),
                                       "Right": self.hand(x=215+15*i)})
            self.assertIn("move", event)
            self.assertFalse(self.mouse.scroller.rate)

    @classmethod
    def relaxed(cls, y):
        hand = cls.hand(y=y)
        hand[8] = hand[6]
        return hand

    def test_height_alone_never_scrolls(self):
        for _ in range(5):
            self.assertEqual(self.mouse.update({"Left": self.hand(), "Right": self.relaxed(300)}), {})
            self.assertFalse(self.mouse.scroller.rate)

    def test_height_scroll_speed_and_direction(self):
        def ticks(gap, fps):
            self.mouse.reset()
            self.both()
            total = 0
            self.mouse.scroller.clock = lambda: now
            for frame in range(fps+1):
                now = frame/fps
                event = self.mouse.update({"Left": self.hand("index"), "Right": self.hand("index", y=200+gap)})
                self.assertNotIn("move", event)
                total += event.get("scroll", 0)
            return total

        self.assertEqual(ticks(15, 30), 0)
        self.assertGreater(ticks(-120, 30), ticks(-55, 30))
        self.assertLess(ticks(120, 30), ticks(55, 30))
        self.assertGreater(ticks(-55, 30), 0)
        self.assertLess(ticks(55, 30), 0)
        self.assertAlmostEqual(ticks(120, 60), ticks(120, 20), delta=1)

    def test_scroll_stops_and_reanchors(self):
        now = 0
        self.mouse.scroller.clock = lambda: now
        self.both()
        hands = {"Left": self.hand("index"), "Right": self.hand("index", y=320)}
        self.mouse.update(hands)
        now += .1
        self.assertLess(self.mouse.update(hands)["scroll"], 0)
        self.assertEqual(self.mouse.update({"Right": self.hand()}), {})
        self.assertFalse(self.mouse.scroller.rate)
        self.assertEqual(self.mouse.update(hands), {})
        self.assertEqual(self.both(), {})
        self.assertFalse(self.mouse.scroller.rate)

    def test_either_release_stops_height_scroll(self):
        for released in ("Left", "Right"):
            self.mouse.reset()
            self.both()
            hands = {"Left": self.hand("index"), "Right": self.hand("index", y=320)}
            self.mouse.update(hands)
            self.assertLess(self.mouse.scroller.rate, 0)
            hands[released] = self.hand()
            self.assertEqual(self.mouse.update(hands), {})
            self.assertFalse(self.mouse.scroller.rate)
            self.assertEqual(self.both(), {})

    def test_scroll_survives_occlusion_without_replaying_ticks(self):
        now = 0
        self.mouse.gap.clock = self.mouse.scroller.clock = lambda: now
        self.both()
        hands = {"Left": self.hand("index"), "Right": self.hand("index", y=320)}
        self.mouse.update(hands)
        now = .1
        self.assertLess(self.mouse.update(hands)["scroll"], 0)
        self.assertEqual(self.mouse.update({"Left": hands["Left"]}), {})
        now = .3
        self.assertEqual(self.mouse.update(hands), {})
        now = .4
        self.assertLess(self.mouse.update(hands)["scroll"], 0)
        self.mouse.update({})
        now = .7
        self.assertEqual(self.mouse.update(hands), {})
        self.assertFalse(self.mouse.scrolling)

    def test_cancel_loss(self):
        self.both()
        self.both("index")
        self.both("index")
        self.assertEqual(self.mouse.update({}), {})
        for _ in range(3):
            self.assertEqual(self.both("index"), {})
        self.assertEqual(self.both(), {})

    def test_single_frame(self):
        self.both()
        self.both("index")
        self.assertEqual(self.both(), {})

    def test_depth_and_knuckle_overlap_are_not_contact(self):
        for reason in ("depth", "knuckle", "multiple"):
            self.mouse.reset()
            self.mouse.update({"Left": self.hand()})
            hand = [(*point, 0) for point in self.hand("index")]
            if reason == "depth":
                hand[8] = (*hand[4][:2], 45)
            elif reason == "knuckle":
                hand[3] = hand[8]
            else:
                hand[12] = hand[8]
            for _ in range(3):
                self.assertNotIn("click", self.mouse.update({"Left": hand}))
            self.assertNotIn("click", self.mouse.update({"Left": self.hand()}))

    def test_fist_cancels_pending_pinch(self):
        self.mouse.update({"Left": self.hand()})
        for _ in range(3):
            self.mouse.update({"Left": self.hand("index")})
        fist = self.hand("index")
        fist[0] = (200, 300)
        for tip in Pinch.TIPS.values():
            fist[tip-2] = (200, 130)
        for _ in range(3):
            self.assertNotIn("click", self.mouse.update({"Left": fist}))
        self.assertNotIn("click", self.mouse.update({"Left": self.hand()}))

    def test_hand_override(self):
        self.mouse = Mouse({"Either hand": {"Thumb to index": "Left click"},
                            "Left hand": {"Thumb to index": "Disabled"}})
        for side, expected in (("Left", {}), ("Right", {"hold": "left"})):
            self.mouse.update({side: self.hand()})
            for _ in range(2):
                event = self.mouse.update({side: self.hand("index")})
            self.assertEqual(event, expected)
            self.assertEqual(self.mouse.update({side: self.hand()}), {})

    def test_invalid_binding(self):
        with self.assertRaisesRegex(ValueError, "Unknown action"):
            Mouse({"Either hand": {"Thumb to index": "Typo"}})

    def test_custom_combo(self):
        self.mouse = Mouse({"Both hands": {"Left thumb to index + Right thumb to middle": "Middle click"}})
        self.both()
        self.both("index", "middle")
        self.both("index", "middle")
        self.assertEqual(self.both("index"), {})
        self.assertEqual(self.both(), {"click": "middle"})
