from dataclasses import dataclass
from itertools import permutations
from math import dist, isfinite


@dataclass
class Track:
    center: tuple
    velocity: tuple
    time: float

    def predict(self, now):
        return tuple(p + v*min(.13, now-self.time) for p, v in zip(self.center, self.velocity))


class Identity:
    """Assign detections to anatomical sides using motion and handedness evidence."""

    def __init__(self, minimum=.65):
        self.minimum = minimum
        self.tracks = {}
        self.scores = {}
        self.uncertain = False

    @staticmethod
    def center(points):
        return tuple(sum(points[i][axis] for i in (0, 5, 9, 13, 17))/5 for axis in (0, 1))

    def assign(self, detections, now):
        self.tracks = {k: v for k, v in self.tracks.items() if now-v.time < .45}
        self.scores = {}
        valid = []
        for item in detections:
            hand = item["points"]
            if (item["side"] in ("Left", "Right") and self.minimum <= item["score"] <= 1
                    and len(hand) == 21 and all(len(p) == 3 and all(map(isfinite, p)) for p in hand)
                    and dist(hand[5][:2], hand[17][:2]) >= 20):
                valid.append((item, self.center(hand)))
        self.uncertain = len(valid) != len(detections)
        if not valid or len(valid) > 2:
            return {}

        def cost(pair):
            side, (item, center) = pair
            track = self.tracks.get(side)
            mismatch = side != item["side"]
            if not track:
                return 150 if mismatch else 42
            delta = dist(track.predict(now), center)
            return min(delta, 180) + (55*item["score"] if mismatch else 0)

        choices = sorted((sum(map(cost, zip(order, valid))), order)
                         for order in permutations(("Left", "Right"), len(valid)))
        if choices[1][0]-choices[0][0] < 12:
            self.uncertain = True
            return {}
        result = {}
        for side, (item, center) in zip(choices[0][1], valid):
            old = self.tracks.get(side)
            if side != item["side"] and (not old or dist(old.predict(now), center) > 80):
                self.uncertain = True
                continue
            velocity = (0., 0.)
            if old and .001 < now-old.time < .15:
                velocity = tuple(.55*v + .45*max(-1500, min(1500, (p-q)/(now-old.time)))
                                 for v, p, q in zip(old.velocity, center, old.center))
            self.tracks[side] = Track(center, velocity, now)
            self.scores[side] = item["score"]
            result[side] = item["points"]
        return result
