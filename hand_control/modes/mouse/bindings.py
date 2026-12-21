import json
from dataclasses import replace
from ...accessibility.audio import GestureAudio
from ...accessibility.training import PersonalGestures
from ...accessibility.preferences import Preferences
import os
import sys

from ...actions.shortcuts import Shortcuts
from ...actions.rotation import Rotation
from ...actions.modifiers import ClickModifiers
from ...gestures.combinations import Combinations
from ...gestures.finger_modifiers import FingerModifiers
from ...gestures.modifier_families import ModifierFamilies
from ...gestures.pointer_poses import PointerPoses
from ...gestures.comfort import Comfort
from ...paths import BINDINGS


class Bindings:
    ACTIONS = {"Left click": "left", "Right click": "right", "Middle click": "middle",
               "Disabled": None}
    SWIPES = {"4 fingers left": "Disabled", "4 fingers right": "Disabled",
              "4 fingers down": "Disabled", "2 fingers left": "Back", "2 fingers right": "Forward",
              "3 fingers left": "Previous window", "3 fingers right": "Next window",
              "3 fingers up": "Disabled", "3 fingers down": "Disabled"}
    COMMANDS = {"Previous app": {"shortcut": "previous app"},
                "Next app": {"shortcut": "next app"}, "Show desktop": {"shortcut": "show desktop"},
                "Back": {"navigate": "back"}, "Forward": {"navigate": "forward"},
                "Previous window": {"window": "previous"}, "Next window": {"window": "next"},
                "Next Space": {"mac": "right"}, "Previous Space": {"mac": "left"},
                "Mission Control": {"mac": "up"}, "App Exposé": {"mac": "down"},
                "Disabled": {}}
    FINGERS = ("index", "middle", "ring", "pinky")

    @classmethod
    def pinch_hands(cls, bindings):
        # Unbound hands must never enter pinch state or interrupt trackpad input.
        if any("+" in key and action for key, action in bindings.items()):
            return {"Left", "Right"}
        return {side for side in ("Left", "Right")
                if any(bindings.get(f"{side}.{finger}", bindings.get(finger))
                       for finger in cls.FINGERS)}

    @classmethod
    def load(cls, config=None, *, include_rules=False):
        if config is None:
            config = json.loads(BINDINGS.read_text())
        config = dict(config)
        families = config.pop(ModifierFamilies.FIELD, {})
        sticky = config.pop(ModifierFamilies.STICKY, False)
        FingerModifiers.read(config)
        config.pop(FingerModifiers.FIELD, None)
        ClickModifiers(config)
        config.pop("Click modifiers", None)
        Rotation.load(config)
        config.pop("App rotation", None)
        sounds = config.pop("Gesture chimes", {})
        if not isinstance(sounds, dict) or any(v not in GestureAudio.OPTIONS for v in sounds.values()):
            raise ValueError("Invalid gesture chime.")
        PersonalGestures.validate(config.pop("Trained gestures", []))
        access = Preferences.load(config)
        config.pop("Accessibility", None)
        pointer = PointerPoses(config.pop("Pointer poses", {}))
        rules = config.pop("Gestures", [])
        mode_rules = config.pop("Mode gestures", {})
        commands = config.pop("Mode shortcuts", {})
        if not isinstance(commands, dict) or commands.keys() - {"media", "presentation", "navigation"}:
            raise ValueError("Unknown command mode")
        for group in commands.values():
            if (not isinstance(group, dict) or group.keys() - cls.SWIPES.keys()
                    or any(action not in Shortcuts.COMMANDS and action != "Disabled" for action in group.values())):
                raise ValueError("Invalid mode shortcut")
        if not isinstance(mode_rules, dict) or mode_rules.keys() - {"media","navigation","presentation"}:
            raise ValueError("Unknown gesture mode.")
        comfort = Comfort.load(config.pop("Comfort", {}))
        cursor_hand = config.pop("Cursor hand", "Right")
        if cursor_hand not in ("Left", "Right"):
            raise ValueError("Cursor hand must be Left or Right.")
        ignore = tuple(8+i*4 for i,name in enumerate(Preferences.FINGERS) if name in access["Ignored fingers"])
        smoothing = access[cursor_hand+" smoothing"] or comfort.smoothing_ms
        contact = min(.65,comfort.contact+access["Contact tolerance"]/100)
        comfort = replace(comfort, ignored=ignore, contact_type=access["Contact"],
                          noise=access["Dead zone"] or (3 if access["Tremor"] else 0),
                          smoothing_ms=max(55,smoothing) if access["Tremor"] else smoothing,
                          prediction_ms=0 if access["Tremor"] else comfort.prediction_ms,
                          contact=contact, release=max(contact+.08,comfort.release),
                          min_swipe={"Full":75,"Small":40,"Very small":20}[access["Reach"]])
        overrides = config.pop("Swipes", {})
        mac = config.pop("Mac swipes", {})
        for group in (overrides, mac):
            if not isinstance(group, dict) or group.keys() - cls.SWIPES.keys():
                raise ValueError("Unsupported swipe direction or finger count.")
        if os.getenv("HAND_CONTROL_HOST", sys.platform) == "darwin":
            overrides = overrides | mac
        swipes = {}
        for gesture, command in (cls.SWIPES | overrides).items():
            if command not in cls.COMMANDS:
                raise ValueError(f"Invalid swipe action: {command}")
            swipes[gesture] = cls.COMMANDS[command]
        names = {f"Thumb to {finger}": finger for finger in cls.FINGERS}
        chords = {f"Left thumb to {a} + Right thumb to {b}": f"{a}+{b}"
                  for a in cls.FINGERS for b in cls.FINGERS}
        groups = {"Either hand": "", "Left hand": "Left.", "Right hand": "Right.",
                  "Both hands": ""}
        result = {}
        for group, entries in config.items():
            if group not in groups or not isinstance(entries, dict):
                raise ValueError(f"Invalid bindings group {group!r}. Use {', '.join(groups)}.")
            gestures = chords if group == "Both hands" else names
            for gesture, action in entries.items():
                if gesture not in gestures:
                    raise ValueError(f"Unknown gesture in {group}: {gesture!r}. Try {next(iter(gestures))!r}.")
                if (group, gesture, action) == ("Left hand", "Thumb to pinky", "Media wheel"):
                    result["Left.pinky"] = "wheel"
                    continue
                if (group, gesture, action) == ("Both hands", "Left thumb to middle + Right thumb to middle", "Zoom and rotate"):
                    result["middle+middle"] = "transform"
                    continue
                if action == "Scroll" and group == "Both hands" and gestures[gesture] == "index+index":
                    result["index+index"] = "scroll"
                    continue
                if action not in cls.ACTIONS:
                    raise ValueError(f"Unknown action {action!r}. Use {', '.join(cls.ACTIONS)}.")
                result[groups[group] + gestures[gesture]] = cls.ACTIONS[action]
        Combinations.validate(rules, result, pointer, cursor_hand, swipes)
        ModifierFamilies.validate(families, sticky, result, rules)
        if mode_rules:
            from .. import MODES
            for name, gestures in mode_rules.items():
                active = MODES[name].shortcuts | commands.get(name, {})
                Combinations.validate(gestures, {}, side=cursor_hand,
                                      swipes={k:v != "Disabled" for k,v in active.items()})
                if any("shortcut" not in Combinations.ACTIONS[r["Action"]] for r in gestures):
                    raise ValueError("Choose a keyboard shortcut for this mode.")
        values = cursor_hand, result, swipes, comfort
        return (*values, rules, pointer) if include_rules else values
