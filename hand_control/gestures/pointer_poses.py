class PointerPoses:
    """Assign pointing and lifting to distinct poses on the cursor hand."""

    DEFAULTS = {"Move pointer": "Index only", "Reposition": "Open palm"}
    TIPS = {"Index only": 8, "Middle only": 12, "Ring only": 16, "Pinky only": 20}
    OPTIONS = ("One finger", *TIPS, "Open palm", "Disabled")

    def __init__(self, settings):
        if not isinstance(settings, dict) or settings.keys() - self.DEFAULTS.keys():
            raise ValueError("Unknown pointer binding.")
        poses = self.DEFAULTS | settings
        self.move, self.lift = poses["Move pointer"], poses["Reposition"]
        if any(pose not in self.OPTIONS for pose in poses.values()):
            raise ValueError("Choose a valid pointer pose.")
        if self.landmarks(self.move) & self.landmarks(self.lift):
            raise ValueError("Move pointer and Reposition use the same pose. Choose distinct gestures.")

    @classmethod
    def landmarks(cls, pose):
        if pose == "Disabled":
            return set()
        if pose == "One finger":
            return set(cls.TIPS.values())
        return {9 if pose == "Open palm" else cls.TIPS[pose]}

    def resolve(self, fingers, palm):
        tip = 9 if palm else fingers[0] if len(fingers) == 1 else None
        if tip in self.landmarks(self.move):
            return tip, False
        return None, tip in self.landmarks(self.lift)
