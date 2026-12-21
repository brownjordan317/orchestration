class ClickModifiers:
    """Associate keys with a gesture, independently of its recognition thresholds."""

    HOLDS = {"Hold Shift": "shift", "Hold Control": "ctrl", "Hold Alt / Option": "alt",
             "Hold Command / Super": "cmd"}
    KEYS = ("shift", "ctrl", "alt", "cmd")
    ACTIONS = ("Left click", "Right click", "Middle click", "Drag")

    def __init__(self, config):
        self.mapping = (config or {}).get("Click modifiers", {})
        if not isinstance(self.mapping, dict):
            raise ValueError("Click modifiers must be a gesture mapping.")
        for name, keys in self.mapping.items():
            if (not isinstance(name, str) or not isinstance(keys, list)
                    or any(k not in self.KEYS for k in keys) or len(set(keys)) != len(keys)):
                raise ValueError("Choose each click modifier at most once.")

    @staticmethod
    def pinch_key(combo):
        return " + ".join(side + "." + finger for side, finger in combo)

    @classmethod
    def key(cls, recipe):
        if "Source" in recipe:
            return cls.pinch_key((side, recipe[side].split()[0].lower())
                                 for side in ("Left", "Right") if recipe[side].endswith(" pinch"))
        return "|".join(("Gesture", recipe["Left"], recipe["Right"], recipe["Motion"]))

    @classmethod
    def save(cls, config, old, new, keys):
        mapping = config.get("Click modifiers", {})
        if old and old["Action"] in cls.ACTIONS:
            mapping.pop(cls.key(old), None)
        if new and new["Action"] in cls.ACTIONS and keys:
            mapping[cls.key(new)] = list(keys)
        if mapping:
            config["Click modifiers"] = mapping
        else:
            config.pop("Click modifiers", None)

    def apply(self, mode, event, previous):
        if not self.mapping or not ("click" in event or "hold" in event or "toggle_drag" in event):
            return
        if mode.custom.fired:
            name = self.key(mode.custom.fired)
        else:
            combo = previous if "click" in event else mode.combo
            name = self.pinch_key(combo)
        if name and name in self.mapping:
            event["modifiers"] = self.mapping[name]
