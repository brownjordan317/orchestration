from ..gestures.finger_sets import FingerSets
from copy import deepcopy
from .audio import GestureAudio
from math import isfinite


class Preferences:
    """Profile-local, opt-in capabilities and assistance settings."""

    CHOICES = {
        "Hands": ("Both", "Left", "Right"),
        "Contact": ("Thumb to tip", "Thumb to knuckle", "Index to middle", "No pinch"),
        "Reach": ("Full", "Small", "Very small"),
        "Axis": ("Free", "Horizontal", "Vertical", "Dominant"),
        "Chime": GestureAudio.SOUNDS,
        "Feedback": ("Off", "Tone", "Speech", "Tone and speech"),
        "Pointer source": ("Hand", "Head", "Eyes", "Head and hand"),
        "Switch": ("Off", "F8", "F9", "F10", "F12"),
        "Switch action": ("Left click", "Right click", "Toggle drag", "Scroll up", "Scroll down", "Scan actions"),
        "Smile": ("Off", "Left click", "Right click", "Toggle drag", "Scroll up", "Scroll down"),
        "Voice": ("Off", "Offline commands"),
    }
    RANGES = {
        "Dead zone": (0, 15, 0), "Left smoothing": (0,100,0), "Right smoothing": (0,100,0),
        "Click guard": (0,500,0), "Edge speed": (0,900,0), "Snap radius": (0,70,0),
        "Text scale": (100,160,100), "Scan interval": (500,5000,1600),
        "Head gain": (1,20,5), "Hold limit": (2,120,30), "Contact tolerance": (0,40,0),
    }
    FLAGS = ("Arm supported", "Tremor", "Sticky drag", "Large targets", "High contrast",
             "Color safe", "Reduced motion", "Simple view", "Magnifier", "Mouse override",
             "Switch scanning", "Reconnect", "Emergency key")
    FINGERS = ("Index", "Middle", "Ring", "Pinky")

    @classmethod
    def load(cls, config):
        data = (config or {}).get("Accessibility", {})
        defaults = {key:v[0] for key,v in cls.CHOICES.items()}
        defaults.update({key:v[2] for key,v in cls.RANGES.items()})
        defaults.update(dict.fromkeys(cls.FLAGS, False))
        defaults.update({"Ignored fingers":[], "Voice model":"", "Reconnect":True})
        if not isinstance(data,dict) or data.keys()-defaults.keys():
            raise ValueError("Unknown accessibility setting.")
        p = defaults | deepcopy(data)
        for name, choices in cls.CHOICES.items():
            if p[name] not in choices:
                raise ValueError("Invalid setting for "+name)
        for name,(low,high,_) in cls.RANGES.items():
            if type(p[name]) not in (float,int) or not isfinite(p[name]) or not low <= p[name] <= high:
                raise ValueError(f"{name} must be between {low} and {high}.")
        if any(type(p[k]) is not bool for k in cls.FLAGS) or not isinstance(p["Voice model"], str):
            raise ValueError("Invalid accessibility options.")
        if not isinstance(p["Ignored fingers"],list) or any(f not in cls.FINGERS for f in p["Ignored fingers"]):
            raise ValueError("Choose valid fingers.")
        return p

    @classmethod
    def setup(cls, config, prefs):
        """Build a starter map in a separate named profile."""
        cfg = deepcopy(config)
        cfg["Accessibility"] = deepcopy(prefs)
        p = cls.load(cfg)
        side = p["Hands"] if p["Hands"] != "Both" else "Right"
        click = "Left" if p["Hands"] == "Both" else side
        usable = [f for f in cls.FINGERS if f not in p["Ignored fingers"]]
        if not usable and p["Pointer source"] == "Hand":
            raise ValueError("Select a usable finger or choose head or eye control.")
        if p["Contact"] == "Index to middle" and not {"Index","Middle"}.issubset(usable):
            raise ValueError("Index-to-middle contact needs both fingers.")
        cfg["Cursor hand"] = side
        c = cfg.setdefault("Comfort", {})
        if p["Arm supported"]:
            c.update({"Finger extension threshold":.065,"Finger hysteresis":.035})
        if p["Tremor"]:
            c.update({"Smoothing milliseconds":70,"Prediction milliseconds":0})
            cfg["Accessibility"].update({"Dead zone":4,"Click guard":160})
        if p["Reach"] != "Full":
            c["Swipe distance in palm lengths"] = .7 if p["Reach"] == "Small" else .4
        if p["Hands"] == "Both" and p["Contact"] == "Thumb to tip" and not p["Ignored fingers"]:
            return cfg
        for group in ("Left hand","Right hand","Either hand","Both hands","Gestures","Trained gestures"):
            cfg.pop(group,None)
        cfg["Pointer poses"] = {"Move pointer":usable[0]+" only" if usable else "Disabled", "Reposition":"Open palm"}
        cfg["Swipes"] = {}
        cfg["Mac swipes"] = {}
        for count in (2,3,4):
            for direction in ("left","right","up","down"):
                if (count == 2 and direction in ("up","down")) or (count == 4 and direction == "up"):
                    continue
                cfg["Swipes"][f"{count} fingers {direction}"] = "Disabled"
        tips = tuple(i for i, name in FingerSets.NAMES.items() if name in usable)
        rules = []
        def rule(pose, motion, action):
            return {"Left":pose if side=="Left" else "", "Right":pose if side=="Right" else "",
                    "Motion":motion,"Threshold":c.get("Swipe distance in palm lengths",1.25),"Action":action}
        if p["Contact"] == "No pinch":
            if len(usable)>=2:
                rules.append(rule(FingerSets.POSES[tips[:2]],"No movement","Left click"))
            if len(usable)>=3:
                rules.append(rule(FingerSets.POSES[tips[:3]],"No movement","Right click"))
            scroll_pose = "Open palm"
            cfg["Pointer poses"]["Reposition"] = "Disabled"
        else:
            contacts = usable if p["Contact"] != "Index to middle" else ["Index"]
            cfg[click+" hand"] = {"Thumb to "+f.lower():action for f,action in
                                 zip(contacts,("Left click","Right click","Middle click"))}
            scroll_pose = FingerSets.POSES[tips[:2]] if len(usable)>=2 else "Open palm"
            if scroll_pose == "Open palm":
                cfg["Pointer poses"]["Reposition"] = "Disabled"
        rules.extend(rule(scroll_pose,"Swipe "+direction,action) for direction,action in
                     (("up","Scroll up"),("down","Scroll down"),("left","Back"),("right","Forward")))
        cfg["Gestures"] = rules
        cfg["Accessibility"]["Sticky drag"] = True
        return cfg
