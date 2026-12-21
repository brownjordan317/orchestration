class GestureAudio:
    """Identify the same gesture in the editor, practice and live output."""

    SOUNDS = ("Bell", "Pop", "Rise", "Fall", "Double tap", "Soft click")
    OPTIONS = ("Profile default", *SOUNDS, "Silent")
    MAC = {"left": "Previous Space", "right": "Next Space",
           "up": "Mission Control", "down": "App Exposé"}

    @classmethod
    def key(cls, mode, recipe):
        action = recipe["Action"]
        if "Source" not in recipe and "Motion" in recipe:
            return "|".join((mode, "custom", recipe["Left"], recipe["Right"], recipe["Motion"]))
        if recipe.get("Motion", "").startswith("Swipe") and not (recipe["Left"] and recipe["Right"]):
            return mode + "|swipe|" + (recipe["Left"] or recipe["Right"]) + "|" + recipe["Motion"]
        if recipe.get("Motion") == "Pinch" and action.endswith("click"):
            return "|".join((mode, "pinch", recipe["Left"], recipe["Right"]))
        return mode + "|" + action

    @classmethod
    def identify(cls, pipeline, event):
        mode = pipeline.mode
        if mode.custom.fired and event.keys() - {"feedback"}:
            rule = mode.custom.fired
            return rule["Action"], cls.key(pipeline.name, rule)
        if pipeline.trained.matched is not None:
            rule = pipeline.trained.rules[pipeline.trained.matched]
            return rule["Action"], cls.key(pipeline.name, rule)
        for pad in (mode.pad, mode.custom.pad):
            if pad.last_swipe and pad.last_swipe[1] == pipeline.now:
                count, _, direction = pad.last_swipe[0].split()
                pose = {"2":"Two fingers", "3":"Three fingers", "4":"Four fingers"}[count]
                label = cls.label(event)
                return label, pipeline.name + "|swipe|" + pose + "|Swipe " + direction
        label = cls.label(event)
        if label and label.endswith("click"):
            combo = dict(pipeline.previous_combo if "click" in event else getattr(mode, "combo", ()))
            if combo:
                poses = [combo[s].capitalize()+" pinch" if s in combo else "" for s in ("Left","Right")]
                return label, "|".join((pipeline.name, "pinch", *poses))
        if not label and getattr(mode, "wheel", None):
            label = "Media wheel"
        return label, pipeline.name + "|" + label

    @classmethod
    def label(cls, event):
        if "scroll" in event:
            return "Scroll up" if event["scroll"] > 0 else "Scroll down"
        if event.get("hold") == "middle":
            return "Middle click"
        if "hold" in event:
            return "Drag" if "move" in event or event.get("feedback") == "Drag locked" else "Left click"
        if "click" in event:
            return event["click"].capitalize() + " click"
        if "mac" in event:
            return cls.MAC.get(event["mac"], "")
        if "window" in event:
            return event["window"].capitalize() + " window"
        for key in ("shortcut", "navigate"):
            if key in event:
                return event[key].capitalize()
        if "lifted" in event:
            return "Reposition"
        return "Move pointer" if "move" in event else ""
