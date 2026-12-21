import sys
from string import ascii_lowercase, digits


class Rotation:
    """Resolve rotation only for a known foreground application."""

    ACTIONS = ("rotate left", "rotate right")
    PRESETS = {
        "Preview · images and PDFs": ("Cmd+L", "Cmd+R"),
        "Apple Maps": ("Alt+Left", "Alt+Right"),
        "Blender · orbit view": ("Num4", "Num6"),
        "Evince · PDF": ("Ctrl+Left", "Ctrl+Right"),
        "Eye of GNOME · images": ("Ctrl+Shift+R", "Ctrl+R"),
    }
    MAC = {"com.apple.Preview": "Preview · images and PDFs", "com.apple.Maps": "Apple Maps",
           "org.blenderfoundation.blender": "Blender · orbit view"}
    X11 = {"Evince": "Evince · PDF", "Eog": "Eye of GNOME · images", "Blender": "Blender · orbit view"}
    MODIFIERS = ("cmd", "ctrl", "alt", "shift")
    KEYS = (*ascii_lowercase, *digits, "[", "]", "-", "=", "left", "right", "up", "down", "num4", "num6")

    @classmethod
    def defaults(cls):
        apps = cls.MAC if sys.platform == "darwin" else cls.X11 if sys.platform.startswith("linux") else {}
        return {name: list(cls.PRESETS[preset]) for name, preset in apps.items()}

    @classmethod
    def chord(cls, text):
        if not isinstance(text, str):
            raise ValueError("Enter a keyboard shortcut for each rotation direction.")
        parts = tuple(part.strip().lower() for part in text.split("+"))
        mods, key = parts[:-1], parts[-1]
        if key not in cls.KEYS or len(set(mods)) != len(mods) or not set(mods) <= set(cls.MODIFIERS):
            raise ValueError("Use Cmd, Ctrl, Alt or Shift with a letter, number, arrow, bracket, Num4 or Num6.")
        return parts

    @classmethod
    def load(cls, config):
        rules = config.get("App rotation", cls.defaults())
        if not isinstance(rules, dict):
            raise ValueError("App rotation must map application IDs to pairs of shortcuts.")
        result = {}
        for app, pair in rules.items():
            if not isinstance(app, str) or not app.strip() or app != app.strip() or "*" in app:
                raise ValueError("Enter an exact application ID for rotation.")
            if app.casefold() in result:
                raise ValueError("Each application can have only one rotation rule.")
            if not isinstance(pair, list) or len(pair) != 2:
                raise ValueError("Provide left and right rotation shortcuts.")
            left, right = map(cls.chord, pair)
            if left[-1] == right[-1] and set(left[:-1]) == set(right[:-1]):
                raise ValueError("Choose different left and right rotation shortcuts.")
            result[app.casefold()] = (left, right)
        return result

    def __init__(self, config, foreground):
        self.rules = self.load(config)
        self.foreground = foreground

    def route(self, event):
        action = event.get("shortcut")
        if action not in self.ACTIONS:
            return event
        app = self.foreground.current()
        pair = self.rules.get(app.casefold()) if app else None
        if not pair:
            return {"feedback": "Rotation off for " + (app or "unknown app")}
        return event | {"rotation_keys": pair[self.ACTIONS.index(action)]}
