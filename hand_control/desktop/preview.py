from contextlib import AbstractContextManager
from time import monotonic

import cv2

from ..gestures.radial import RadialMenu


class Preview(AbstractContextManager):
    title = "Hand Control"

    def __init__(self):
        self.start = monotonic()
        self.frames = 0
        self.fps = 0
        self.action_until = 0

    def show(self, view, hands, event, active, blocked=None, recording=False):
        for side, points in hands.items():
            color = (70, 245, 170) if side == "Right" else (255, 190, 80)
            for x, y in points:
                cv2.circle(view, (round(x), round(y)), 4, color, -1)
            cv2.putText(view, side, tuple(map(round, points[0])),
                        cv2.FONT_HERSHEY_SIMPLEX, .6, color, 2)
        status = "ACTIVE" if active else "PREVIEW"
        detail = event.get("click", "scroll" if "scroll" in event else f"{len(hands)} hands")
        if "move" in event:
            detail = "MOVING"
        if event.get("lifted"):
            detail = "LIFTED"
        detail = event.get("feedback", detail)
        if detail.startswith("MEDIA WHEEL "):
            cx, cy = view.shape[1]//2, view.shape[0]//2
            cv2.circle(view, (cx, cy), 109, (34, 41, 32), -1)
            for direction, (dx, dy) in RadialMenu.OFFSETS.items():
                color = (100, 240, 200) if detail.endswith(direction.upper()) else (245, 245, 245)
                label = RadialMenu.ITEMS[direction]
                width = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, .54, 1)[0][0]
                cv2.putText(view, label, (cx+dx-width//2, cy+dy+5),
                            cv2.FONT_HERSHEY_SIMPLEX, .54, color, 1, cv2.LINE_AA)
        if detail == "TRACKING GAP":
            self.action_until = 0
        if "shortcut" in event:
            self.action = event["shortcut"].upper()
            self.action_until = monotonic() + .65
        elif "mac" in event:
            self.action = {"left": "PREVIOUS SPACE", "right": "NEXT SPACE",
                           "up": "MISSION CONTROL", "down": "APP EXPOSE"}[event["mac"]]
            self.action_until = monotonic() + .65
        elif "scroll" in event:
            self.action = "SCROLL UP" if event["scroll"] > 0 else "SCROLL DOWN"
            self.action_until = monotonic() + .3
        elif "window" in event:
            self.action = event["window"].upper() + " WINDOW"
            self.action_until = monotonic() + .6
        elif "navigate" in event or "click" in event:
            self.action = (event["navigate"].upper() if "navigate" in event
                           else event["click"].upper() + " CLICK")
            self.action_until = monotonic() + .6
        if monotonic() < self.action_until and not detail.startswith("SCROLL"):
            detail = self.action
        cv2.rectangle(view, (0, 0), (640, 35), (30, 30, 30), -1)
        hint = "Space: pause" if active else "Space: enable mouse"
        message = f"{status} | {detail} | {hint}   Q: quit"
        if recording:
            cv2.putText(view, "REC", (view.shape[1]-60, view.shape[0]-14),
                        cv2.FONT_HERSHEY_SIMPLEX, .6, (40, 60, 255), 2)
        if blocked:
            message = f"BLOCKED | Allow {blocked} | Space: retry   Q: quit"
        cv2.putText(view, message,
                    (10, 24), cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 1)
        self.frames += 1
        now = monotonic()
        if now - self.start >= 0.5:
            self.fps = round(self.frames / (now - self.start))
            self.frames, self.start = 0, now
        cv2.putText(view, f"{self.fps} FPS", (10, view.shape[0]-12),
                    cv2.FONT_HERSHEY_SIMPLEX, .6, (255, 255, 255), 2)
        cv2.imshow(self.title, view)
        key = cv2.waitKey(1) & 255
        if key in (27, ord("q")) or cv2.getWindowProperty(self.title, cv2.WND_PROP_VISIBLE) < 1:
            return "quit"
        if key == ord("r"):
            return "record"
        if key == 32:
            return "toggle"

    def __exit__(self, *exc):
        cv2.destroyAllWindows()
