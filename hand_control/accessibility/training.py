from collections import deque
from math import dist, isfinite, sqrt

from ..gestures.combinations import Combinations


class PersonalGestures:
    """Compare short trajectories normalized by hand size and starting location."""

    def __init__(self, rules):
        self.matched = None
        self.rules = rules
        self.sides = {rule["Hand"] for rule in rules}
        self.reset()

    @staticmethod
    def validate(rules):
        if not isinstance(rules,list) or len(rules)>24:
            raise ValueError("Use at most 24 learned movements.")
        for rule in rules:
            if (not isinstance(rule,dict) or rule.get("Hand") not in ("Left","Right")
                    or rule.get("Action") not in Combinations.ACTIONS
                    or not {"shortcut","click"}.intersection(Combinations.ACTIONS[rule["Action"]])):
                raise ValueError("Invalid learned action.")
            samples = rule.get("Examples")
            if not isinstance(samples,list) or len(samples)!=3 or any(
                not isinstance(v,list) or len(v)!=144 or
                any(type(x) not in (float,int) or not isfinite(x) for x in v) for v in samples):
                raise ValueError("Each movement needs three valid demonstrations.")

    @staticmethod
    def feature(hand):
        size = max(20,dist(hand[5],hand[17]),dist(hand[0],hand[9]))
        return tuple(v/size for i in (0,4,8,12,16,20) for v in hand[i][:2])

    @staticmethod
    def vector(samples):
        rows = [samples[round(i*(len(samples)-1)/11)] for i in range(12)]
        return [round(v-rows[0][j],4) for row in rows for j,v in enumerate(row)]

    @staticmethod
    def distance(a,b):
        return dist(a,b)/sqrt(len(a))

    @classmethod
    def check(cls, sample, previous):
        if cls.distance(sample,[0]*144)<.08:
            raise ValueError("Too little movement. Repeat with a clearer motion.")
        if previous and cls.distance(previous[0],sample)>.42:
            raise ValueError("That example differed from the first. Try this example again.")

    def reset(self):
        self.windows = {s:deque() for s in self.sides}
        self.until = 0

    def recognize(self, hands, now):
        self.matched = None
        if not self.rules or now < self.until:
            return {}
        choices = []
        for side, window in self.windows.items():
            if side not in hands:
                window.clear()
                continue
            window.append((now,self.feature(hands[side])))
            while window and now-window[0][0]>1.2:
                window.popleft()
            if len(window)<8 or now-window[0][0]<1.05:
                continue
            sample = self.vector([v for _,v in window])
            energy = self.distance(sample,[0]*144)
            for index, rule in enumerate(self.rules):
                if rule["Hand"]!=side:
                    continue
                examples = rule["Examples"]
                error = sorted(self.distance(sample,v) for v in examples)[1]
                spread = max(self.distance(examples[0],v) for v in examples)
                limit = min(.25,max(.065,spread*1.3),.6*energy)
                if error < limit:
                    choices.append((error,rule["Action"],index))
        if not choices:
            return {}
        choices.sort()
        if len(choices)>1 and choices[1][0]-choices[0][0]<.035:
            return {}
        self.reset()
        self.matched = choices[0][2]
        self.until = now+1.2
        return dict(Combinations.ACTIONS[choices[0][1]])
