from itertools import combinations
from math import dist


class FingerSets:
    """One map for tracking, saved pose IDs, previews and conflict checks."""

    NAMES = {4: "Thumb", 8: "Index", 12: "Middle", 16: "Ring", 20: "Pinky"}
    SWIPES = {2: (8, 12), 3: (8, 12, 16), 4: (8, 12, 16, 20)}
    LEGACY = {(8,): "Point", SWIPES[2]: "Two fingers", SWIPES[3]: "Three fingers",
              SWIPES[4]: "Four fingers", tuple(NAMES): "Open palm"}

    @classmethod
    def label(cls, pose):
        if pose == "One finger":
            return "Any single finger (except thumb)"
        tips = cls.TIPS.get(pose)
        if not tips or pose == "Open palm":
            return pose
        return " + ".join(cls.NAMES[i] for i in tips) + (" only" if len(tips) == 1 else "")

    @classmethod
    def catalog(cls):
        result = {}
        for count in range(1, 6):
            for tips in combinations(cls.NAMES, count):
                label = " + ".join(cls.NAMES[i] for i in tips)
                if count == 1:
                    label += " only"
                result[tips] = cls.LEGACY.get(tips, label)
        return result

    @classmethod
    def swipe_label(cls, key):
        count, _, direction = key.split()
        return cls.label(cls.POSES[cls.SWIPES[int(count)]]) + " · " + direction

    @staticmethod
    def thumb_out(hand):
        # A straight thumb must also reach beyond the index side of the palm.
        width = dist(hand[5], hand[17])
        base, joint, tip = hand[2:5]
        path = dist(base, joint) + dist(joint, tip)
        return (width > 0 and dist(base, joint) > .08 * width
                and dist(base, tip) > .88 * path
                and dist(tip, hand[5]) > .55 * width
                and dist(tip, hand[17]) > dist(joint, hand[17]) + .08 * width)


FingerSets.POSES = FingerSets.catalog()
FingerSets.TIPS = {pose: tips for tips, pose in FingerSets.POSES.items()}
