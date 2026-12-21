from math import dist
from time import monotonic
from .comfort import Comfort


class Pinch:
    TIPS = {"index": 8, "middle": 12, "ring": 16, "pinky": 20}

    @classmethod
    def point(cls, hand, finger, kind="Thumb to tip"):
        """Screen-space midpoint of the thumb tip and the selected fingertip."""
        thumb, tip = (hand[i] for i in cls.contacts(kind,finger))
        return (thumb[0]+tip[0])/2, (thumb[1]+tip[1])/2

    def __init__(self, comfort=Comfort(), clock=monotonic, modifiers=()):
        self.modifiers = set(modifiers)
        self.extra = ()
        self.clock = clock
        self.uncertain_since = None
        self.comfort = comfort
        self.armed = False
        self.cancelled = False
        self.finger = None

    @classmethod
    def contacts(cls, kind, finger):
        if kind == "Index to middle":
            return 8, 12
        return 4, cls.TIPS[finger] - (2 if kind == "Thumb to knuckle" else 0)

    def retain(self, points, width, gaps, stable, ambiguous=False):
        """Debounce marginal releases only after a specific contact was acquired."""
        if not self.finger:
            self.uncertain_since = None
            return False
        gap = gaps[self.finger]
        limit = self.comfort.release
        if gap < limit and not ambiguous:
            self.uncertain_since = None
            return True
        a, b = self.contacts(self.comfort.contact_type, self.finger)
        projected = dist(points[a][:2], points[b][:2]) / width
        # Clear separation releases immediately. Depth estimates are less reliable
        # when the tips overlap in the camera image.
        if stable and projected < limit + .14 and gap < limit + .28:
            now = self.clock()
            if self.uncertain_since is None:
                self.uncertain_since = now
            if now - self.uncertain_since < min(.11, self.comfort.grace_ms / 1000):
                return True
        self.uncertain_since = None
        return False

    def chord(self, points, gaps, width):
        """Accept a single button fingertip plus configured modifier contacts."""
        if not self.modifiers:
            return None
        near = [name for name, gap in gaps.items() if gap < self.comfort.contact]
        primary = [name for name in near if name not in self.modifiers]
        if len(primary) != 1 or len(near) not in (2, 3):
            return None
        thumb = points[4]
        tips = []
        for name in near:
            i = self.TIPS[name]
            tip = points[i]
            gap = dist(thumb, tip)
            if (dist(tip[:2], thumb[:2]) >= .83*self.comfort.contact*width
                    or dist(tip, points[3]) <= gap or dist(thumb, points[i-1]) <= gap
                    or any(dist(tip, other) < .055*width for other in tips)):
                return None
            tips.append(tip)
        return primary[0], tuple(name for name in near if name != primary[0])

    def update(self, points, *, stable=True):
        self.extra = ()
        kind = self.comfort.contact_type
        available = {name:i for name,i in self.TIPS.items() if i not in self.comfort.ignored}
        if kind == "No pinch" or not available:
            return None
        if kind != "Thumb to tip":
            if kind == "Index to middle":
                if not {"index","middle"}.issubset(available):
                    return None
                available = {"index":8}
            width = max(1, dist(points[5],points[17]), .75*dist(points[0],points[9]))
            gaps = {name:dist(*(points[i] for i in self.contacts(kind,name)))/width for name in available}
            nearest = min(gaps,key=gaps.get)
            if self.retain(points, width, gaps, stable):
                return self.finger
            self.finger = None
            if gaps[nearest] >= self.comfort.release:
                self.armed = True
            elif self.armed and gaps[nearest] < self.comfort.contact:
                self.finger, self.armed = nearest, False
            return self.finger
        width = max(dist(points[5], points[17]), .75 * dist(points[0], points[9]))
        thumb = points[4]
        gaps = {name: dist(thumb, points[i]) / width for name, i in available.items()}
        closest = min(gaps,key=gaps.get)
        second = min((v for k,v in gaps.items() if k != closest),default=1)
        tip = points[self.TIPS[closest]]
        # A fist can bring several fingertips underneath a resting thumb.
        curled = sum(dist(points[i], points[0]) + .08*width < dist(points[i-2], points[0])
                     for i in available.values())
        # Three curled supporting fingers are common during an index pinch.
        # Reject a buried fingertip or ambiguous contact, not a pointing pose.
        buried = dist(tip, points[0]) + .08*width < dist(points[self.TIPS[closest]-2], points[0])
        chord = self.chord(points, gaps, width) if curled < 3 else None
        if chord and (self.armed or self.finger == chord[0]
                      or (not stable and self.finger in chord[1])):
            self.finger, self.extra = chord
            self.armed = self.cancelled = False
            self.uncertain_since = None
            return self.finger
        ambiguous = (curled >= 3 and buried) or second < .26
        self.cancelled = False
        if self.retain(points, width, gaps, stable, ambiguous):
            return self.finger
        self.cancelled = ambiguous
        if self.cancelled:
            self.armed = False
            self.finger = None
            return None
        self.finger = None
        if gaps[closest] >= self.comfort.release:
            self.armed = True
        elif (self.armed and gaps[closest] < self.comfort.contact
              and dist(tip[:2], thumb[:2]) < .83*self.comfort.contact*width
              and dist(tip, points[3]) > dist(tip, thumb)
              and dist(thumb, points[self.TIPS[closest]-1]) > dist(tip, thumb)):
            self.finger = closest
            self.armed = False
        return self.finger
