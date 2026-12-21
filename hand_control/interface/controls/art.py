from functools import lru_cache

from PySide6.QtCore import Qt, QRectF, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor
from PySide6.QtSvg import QSvgRenderer

from ...gestures.finger_sets import FingerSets


class Art:
    """Resolution-independent illustrations shared by menus and navigation."""

    PATHS = {
        "camera":"M4 6h10v12H4z M14 10l7-4v12l-7-4",
        "gallery":"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
        "access":"M10 4a2 2 0 1 0 4 0a2 2 0 1 0-4 0 M3 8l9 2 9-2 M12 10v4l-5 7 M12 14l5 7",
        "pointer":"M5 3l14 10-7 1 4 6-3 1-4-7-4 4z",
        "mouse":"M5 10a7 7 0 0 1 14 0v4a7 7 0 0 1-14 0z M5 11h14 M12 3v8",
        "keys":"M2 5h20v14H2z M6 9h.2 M10 9h.2 M14 9h.2 M18 9h.2 M6 12h.2 M10 12h.2 M14 12h.2 M18 12h.2 M8 15h8",
        "shift":"M12 3l10 11h-6v7H8v-7H2z",
        "ctrl":"M4 15l8-8 8 8",
        "alt":"M3 6h5l7 12h6 M14 6h7",
        "cmd":"M9 9H6a3 3 0 1 1 3-3v12a3 3 0 1 1-3-3h12a3 3 0 1 1-3 3V6a3 3 0 1 1 3 3z",
        "play":"M7 4l13 8-13 8z", "pause":"M8 5v14 M16 5v14",
        "plus":"M12 4v16 M4 12h16", "minus":"M4 12h16",
        "check":"M4 13l5 5L20 6", "off":"M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M6 18L18 6",
        "target":"M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0 M12 12L21 3",
        "speaker":"M3 9h4l5-5v16l-5-5H3z M16 8q4 4 0 8 M19 5q7 7 0 14",
        "shield":"M12 2l8 3v6q0 7-8 11-8-4-8-11V5z M8 12l3 3 5-6",
        "window":"M3 4h18v16H3z M3 9h18 M7 6.5h.1 M10 6.5h.1",
        "slides":"M2 4h20 M4 4v12h16V4 M12 16v3 M8 22l4-3 4 3",
        "edit":"M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4",
        "move":"M3 12h18 M12 3v18 M6 9l-3 3 3 3 M18 9l3 3-3 3 M9 6l3-3 3 3 M9 18l3 3 3-3",
        "right":"M3 12h18 M14 5l7 7-7 7", "left":"M21 12H3 M10 5l-7 7 7 7",
        "up":"M12 21V3 M5 10l7-7 7 7", "down":"M12 3v18 M5 14l7 7 7-7",
        "apart":"M2 12h7 M6 8l-4 4 4 4 M22 12h-7 M18 8l4 4-4 4",
        "together":"M2 12h8 M6 8l4 4-4 4 M22 12h-8 M18 8l-4 4 4 4",
        "rotate":"M20 10a8 8 0 1 0-2 8 M20 4v6h-6",
        "undo":"M4 10a8 8 0 1 1 2 8 M4 4v6h6",
        "still":"M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M10 12h4",
        "tune":"M3 6h4m4 0h10 M3 12h11m4 0h3 M3 18h5m4 0h9 M7 4h4v4H7z M14 10h4v4h-4z M8 16h4v4H8z",
        "record":"M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M8 12a4 4 0 1 0 8 0a4 4 0 1 0-8 0",
        "search":"M3 10a7 7 0 1 0 14 0a7 7 0 1 0-14 0 M15 15l6 6",
        "pin":"M9 3h6l1 7 4 4H4l4-4z M12 14v8",
        "learn":"M2 9l10-5 10 5-10 5z M6 11v6q6 5 12 0v-6 M22 9v7",
        "help":"M3 12a9 9 0 1 0 18 0a9 9 0 1 0-18 0 M9 9a3 3 0 1 1 4 3q-1 0-1 2 M12 17h.1",
        "flow":"M3 3h7v6H3z M14 15h7v6h-7z M6 9v9h8 M11 15l3 3-3 3",
    }
    NAMES = {
        "Tracking":"camera", "Gesture library":"gallery", "Accessibility":"access",
        "Guided setup":"flow", "Movement":"move", "Display & audio":"speaker",
        "Safety":"shield", "Other inputs":"keys", "Practice":"target", "Learn a gesture":"learn",
        "App rotation":"rotate", "Sensitivity":"tune", "Bindings":"mouse", "Commands":"keys",
        "Mouse":"mouse", "Hold a key":"keys", "Navigation":"right", "Editing":"edit",
        "Windows":"window", "Spaces":"gallery", "Media":"play", "Slides":"slides",
        "Move pointer":"pointer", "Drag":"move", "Reposition":"up", "Media wheel":"record",
        "Pull apart":"apart", "Bring together":"together", "Right higher":"up", "Right lower":"down",
        "Turn clockwise":"rotate", "Turn counterclockwise":"undo", "No movement":"still",
        "Back":"left", "Forward":"right", "Undo":"undo", "Rotate left":"undo", "Rotate right":"rotate",
        "Zoom in":"plus", "Zoom out":"minus", "Show desktop":"window", "Mission Control":"gallery",
        "App Exposé":"gallery", "Play pause":"play", "Mute":"off", "Start slides":"play", "End slides":"off",
        "Option":"alt", "Super":"cmd", "Command":"cmd", "Control":"ctrl", "Shift":"shift",
        "Alt":"alt", "Alt / Option":"alt", "Command / Super":"cmd", "Off":"off", "Not used":"off",
        "None":"off", "Disabled":"off", "Full":"apart", "Small":"together", "Very small":"still",
        "No pinch":"off", "Video":"camera", "Record landmarks":"record", "Replay file":"play",
        "Start camera":"camera", "Enable input":"pointer", "Calibrate":"target", "New profile":"plus",
        "Reload":"rotate", "Apply && save":"check", "Save bindings":"check", "Save profile":"check",
        "Finger modifiers":"keys", "+ New gesture":"plus", "Pause animations":"pause",
        "Advanced options":"tune", "Listen":"speaker", "Discard changes":"undo",
    }

    @classmethod
    def symbol(cls, name):
        name = name.removeprefix("Hold ") if name != "Hold a key" else name
        if name.startswith("Swipe "):
            return name.split()[-1]
        if name.startswith(("Previous ", "First ")):
            return "left"
        if name.startswith(("Next ", "Last ")):
            return "right"
        if name.startswith(("Page ", "Scroll ")):
            return name.split()[-1]
        if name.startswith("Volume "):
            return "speaker"
        if name.endswith(" click"):
            return "mouse"
        return cls.NAMES.get(name, name if name in cls.PATHS else "tune")

    @classmethod
    @lru_cache(maxsize=384)
    def icon(cls, name, side="Right", dark=False):
        pix = QPixmap(120, 120)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        finger = next((i for i,n in FingerSets.NAMES.items() if name == n), None)
        if finger:
            name = FingerSets.POSES[(finger,)]
        if name in FingerSets.TIPS or name.endswith(" pinch") and name != "No pinch" or name in (
                "Both","Left","Right","Thumb to tip","Thumb to knuckle","Index to middle","Index only","One finger"):
            from ..builder.animation import GestureClip
            p.setBrush(QColor("#123d39"))
            p.setPen(Qt.NoPen)
            p.drawRoundedRect(QRectF(0,0,120,120),24,24)
            p.setBrush(Qt.NoBrush)
            pose = {"Left":"Open palm","Right":"Open palm","Both":"Open palm","Thumb to tip":"Index pinch",
                    "Thumb to knuckle":"Index pinch","Index to middle":"Two fingers","Index only":"Point",
                    "One finger":"Point"}.get(name,name)
            for direction in ([0,1] if name == "Both" else [int((name if name in ("Left","Right") else side) != "Left")]):
                p.save()
                p.translate(32+direction*56 if name == "Both" else 60,65)
                p.scale(*([.86]*2 if name=="Both" else [1.28]*2))
                GestureClip.hand(p,pose,direction,1,contact=name)
                p.restore()
        else:
            symbol = cls.symbol(name)
            color = "#ffffff" if dark else "#145c50"
            if not dark:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#e4f3ec"))
                p.drawRoundedRect(QRectF(0,0,120,120),24,24)
            fill = ""
            if name in ("Left click","Middle click","Right click"):
                x = {"Left click":6,"Middle click":10,"Right click":14}[name]
                fill = f'<rect x="{x}" y="5" width="4" height="5" rx="1.5" fill="{color}"/>'
            svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{fill}<path d="{cls.PATHS[symbol]}" fill="none" stroke="{color}" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            QSvgRenderer(svg.encode()).render(p, QRectF(10,10,100,100))
        p.end()
        return QIcon(pix)

    @classmethod
    def decorate(cls, button, name, help_text="", size=20, dark=False):
        button.setIcon(cls.icon(name, dark=dark))
        button.setIconSize(QSize(size,size))
        if help_text:
            button.setToolTip(help_text)
            button.setAccessibleDescription(help_text)
