from .finger_sets import FingerSets
from math import isfinite


class Behavior:
    """Optional timing and reference overrides for a composed gesture."""

    OPTIONS = {
        "Activation": ("Automatic","Once","Repeat","Continuous","Toggle drag","Hold"),
        "Release": ("Release pose","Return to start"),
        "Reference": ("Automatic","Wrist","Palm","Thumb tip","Index tip","Middle tip","Ring tip","Pinky tip"),
        "First pose": ("None", *FingerSets.TIPS),
    }
    RANGES = {"Repeat ms":(80,3000,450), "Hold ms":(0,3000,0), "Priority":(0,100,50),
              "Grace ms":(-1,1000,-1),"Acceleration":(0,5,0),"Release percent":(5,95,45)}
    BASE = {"Left","Right","Motion","Threshold","Action"}

    @classmethod
    def validate(cls, rule):
        if not isinstance(rule,dict) or not cls.BASE <= rule.keys() or rule.keys()-cls.BASE-cls.OPTIONS.keys()-cls.RANGES.keys():
            raise ValueError("A gesture needs both poses, motion, threshold and action.")
        for name, options in cls.OPTIONS.items():
            if rule.get(name,options[0]) not in options:
                raise ValueError("Unknown "+name.lower())
        for name,(low,high,default) in cls.RANGES.items():
            n = rule.get(name,default)
            if type(n) not in (int,float) or not isfinite(n) or not low <= n <= high:
                raise ValueError(f"{name} must be between {low} and {high}.")
        if rule.get("Activation") == "Toggle drag" and rule["Action"] not in ("Drag", "Left click"):
            raise ValueError("Toggle drag requires Left click or Drag.")
        if rule.get("Activation") == "Hold" and rule["Action"] not in ("Drag", "Left click", "Middle click"):
            raise ValueError("Hold requires Left click, Middle click or Drag.")
        if rule.get("Release") == "Return to start" and rule["Motion"] == "No movement":
            raise ValueError("Return to start requires a movement.")
        if rule.get("Activation") in ("Once","Repeat","Continuous") and rule["Action"] in ("Move pointer","Drag","Media wheel"):
            raise ValueError("Choose Automatic for continuous pointer controls.")

    @staticmethod
    def reference(hand, name, fallback):
        index = {"Wrist":0,"Palm":9,"Thumb tip":4,"Index tip":8,"Middle tip":12,"Ring tip":16,"Pinky tip":20}.get(name)
        return fallback if index is None else hand[index][:2]
