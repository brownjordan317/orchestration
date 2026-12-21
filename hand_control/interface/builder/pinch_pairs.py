from ...gestures.combinations import Combinations
from ...gestures.modifier_families import ModifierFamilies


class PinchPairs:
    """Suggest unused two-hand shortcuts without replacing single clicks."""

    SUGGESTIONS = {
        "Ring pinch": ("Index pinch", "Hold Control"),
        "Middle pinch": ("Index pinch", "Hold Shift"),
        "Index pinch": ("Middle pinch", "Hold Shift"),
    }

    @classmethod
    def suggest(cls, entries, config, left=None):
        access = config.get("Accessibility", {})
        if access.get("Hands", "Both") != "Both" or access.get("Contact") == "No pinch":
            return None
        allowed = [pose for pose in Combinations.PINCHES
                   if pose.split()[0] not in access.get("Ignored fingers", [])
                   and (access.get("Contact") != "Index to middle" or pose == "Index pinch")]
        used = {(r["Left"], r["Right"]) for r in entries}
        used.update(("", name.capitalize()+" pinch") for name in config.get(ModifierFamilies.FIELD, {}))
        candidates = [left] if left else sorted(
            cls.SUGGESTIONS, key=lambda pose: (pose, cls.SUGGESTIONS[pose][0]) in used)
        for pose in candidates:
            if any(r["Left"] == pose and not r["Right"] and r["Motion"] == "No movement"
                   for r in entries):
                continue
            if pose not in allowed:
                continue
            preferred, action = cls.SUGGESTIONS.get(pose, ("Index pinch", "Hold Control"))
            if left:
                preferred = "Ring pinch"
            for right in sorted(allowed, key=lambda p: p != preferred):
                if (pose, right) not in used and ("", right) not in used:
                    return {"Left": pose, "Right": right, "Motion": "No movement",
                            "Threshold": .8, "Action": action}
        return None
