from math import dist
from statistics import median

from ..accessibility.preferences import Preferences
from ..gestures.pinch import Pinch


class Calibration:
    """Collect only poses available in the selected profile."""

    def __init__(self, config=None):
        p = Preferences.load(config)
        hand = p["Hands"] if p["Hands"] != "Both" else (config or {}).get("Cursor hand","Right")
        contact = hand if p["Hands"] != "Both" else "Left"
        self.samples, self.values, self.steps = [], [], []
        finger = next((f.lower() for f in Preferences.FINGERS if f not in p["Ignored fingers"]), "index")
        self.tip = Pinch.TIPS[finger]
        self.contact = Pinch.contacts(p["Contact"],finger)
        self.min_range = {"Full":90,"Small":45,"Very small":20}[p["Reach"]]
        if p["Contact"] != "No pinch" and len(p["Ignored fingers"]) < 4:
            touch = {"Thumb to tip":f"thumb to {finger}", "Thumb to knuckle":f"thumb to {finger} knuckle",
                     "Index to middle":"index to middle fingertip"}[p["Contact"]]
            self.steps.extend([("open", f"Separate your {contact.lower()} fingertips",contact),
                               ("close",f"Touch {contact.lower()} {touch}",contact)])
        if len(p["Ignored fingers"]) < 4:
            self.steps.append(("point",f"Point comfortably with your {hand.lower()} {finger}",hand))
        self.steps.extend([("left", f"Move your {hand.lower()} wrist to the left of your comfortable range",hand),
                           ("right", f"Move your {hand.lower()} wrist to the right of your comfortable range",hand)])
        self.STEPS = [step[1:] for step in self.steps]
        self.data = {}

    @property
    def step(self):
        return self.STEPS[len(self.values)]

    def add(self, hands):
        key, _, side = self.steps[len(self.values)]
        hand = hands.get(side)
        if not hand:
            self.samples.clear()
            return False
        width = max(dist(hand[5], hand[17]), .75*dist(hand[0], hand[9]))
        if width < 20:
            return False
        if key in ("open","close"):
            value = dist(*(hand[i] for i in self.contact))/width
        elif key == "point":
            value = min(dist(hand[i], hand[self.tip])-dist(hand[i], hand[self.tip-2])
                        for i in (0, self.tip-3))/max(dist(hand[0],hand[9]),dist(hand[5],hand[17]))
        else:
            value = hand[0][0]
        self.samples.append(value)
        if len(self.samples) < 24:
            return False
        value = median(self.samples)
        self.samples.clear()
        if ((key == "open" and value < .48) or (key == "close" and value > .34)
                or (key == "point" and value < .04) or (key == "right" and value-self.data["left"] < self.min_range)):
            raise ValueError("Pose too close to the previous gesture or out of range. Try this step again.")
        self.data[key] = value
        self.values.append(value)
        return True

    def result(self):
        d = self.data
        result = {}
        if "close" in d:
            contact = min(.38,max(.18,d["close"]+.08))
            result.update({"Pinch contact":round(contact,3),
                           "Pinch release":round(max(contact+.1,min(.58,d["open"]*.7)),3)})
        if "point" in d:
            threshold = min(.18,max(.035,d["point"]*.65))
            result.update({"Finger extension threshold":round(threshold,3),"Finger hysteresis":round(threshold*.45,3)})
        return result, round(min(8.,max(1.,960/(d["right"]-d["left"]))),2)
