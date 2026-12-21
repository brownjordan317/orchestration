from copy import deepcopy

from ...modes.mouse.bindings import Bindings
from .catalog import Catalog


class RuleDraft:
    """Translate a card into an editable rule without changing live bindings."""

    def __init__(self, settings, mode):
        self.settings = settings
        self.mode = mode

    def rules(self, config):
        if self.mode == "mouse":
            return deepcopy(config.get("Gestures", []))
        return deepcopy(config.get("Mode gestures", {}).get(self.mode, []))

    def write(self, config, rules):
        if self.mode == "mouse":
            if rules:
                config["Gestures"] = rules
            else:
                config.pop("Gestures", None)
        else:
            groups = config.setdefault("Mode gestures", {})
            if rules:
                groups[self.mode] = rules
            else:
                groups.pop(self.mode, None)
            if not groups:
                config.pop("Mode gestures", None)
        Bindings.load(config)
        return config

    @staticmethod
    def normalize(entry):
        r = {k:v for k,v in entry.items() if k != "Source"}
        for side in ("Left","Right"):
            if r[side] == "Index only":
                r[side] = "Point"
        if r["Motion"] in ("Lift","Move pointer","Pinch"):
            r["Motion"] = "No movement"
        r.setdefault("Threshold", 25 if r["Motion"].startswith("Turn") else
                     1.25 if r["Motion"].startswith("Swipe") else
                     .25 if r["Motion"].startswith("Right") else .8)
        return r

    def native_value(self, source, initial, draft):
        if draft.keys()-{"Left","Right","Motion","Action","Threshold"}:
            return None
        if source in self.settings.pointer.values():
            side = self.settings.side.currentText()
            pose = draft[side]
            if (draft["Action"] == initial["Action"] and draft["Motion"] == "No movement"
                    and pose and not draft["Left" if side == "Right" else "Right"]):
                return "Index only" if pose == "Point" else pose
        elif all(draft[k] == initial[k] for k in ("Left","Right","Motion","Threshold")):
            if source.findText(draft["Action"]) >= 0:
                return draft["Action"]
        return None

    def build(self, entry, index, draft, delete=False):
        source = entry.get("Source")
        rules = self.rules(self.settings.original)
        if source is not None:
            previous = source.currentIndex()
            preserve = source.currentText() in ("Scroll", "Zoom and rotate")
            siblings = [self.normalize(r) for r in Catalog.entries(self.settings, self.mode)
                        if preserve and r["Source"] is source and r["Motion"] != entry["Motion"]]
            native = None if delete else self.native_value(source, self.normalize(entry), draft)
            if native is not None and source.findText(native) < 0:
                native = None
            try:
                source.setCurrentText(native or "Disabled")
                config = self.settings.value()
            finally:
                source.setCurrentIndex(previous)
            if not delete and native is None:
                rules.append(draft)
                index = len(rules)-1
                rules.extend(siblings)
        else:
            config = self.settings.value()
            if delete:
                rules.pop(index)
            elif index is None:
                index = len(rules)
                rules.append(draft)
            else:
                rules[index] = draft
        return self.write(config, rules), index
