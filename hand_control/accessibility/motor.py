from math import hypot


class MotorAssist:
    """Frame-clock cursor assistance. Never manufacture motion after losing the hand."""

    def __init__(self, prefs, side):
        self.p, self.side = prefs, side
        self.reset()

    def reset(self):
        self.previous = self.origin = self.last = None
        self.guard = 0
        self.down = False
        self.lock = None

    def apply(self, event, hands, now, pointing):
        p = self.p
        if not pointing or self.side not in hands:
            self.origin = self.previous = None
            self.lock = None
        dt = 0 if self.last is None else min(.08,now-self.last)
        self.last = now
        down = bool(event.get("hold"))
        if down != self.down or event.get("click"):
            self.guard = now + p["Click guard"]/1000
        self.down = down
        if now < self.guard:
            event.pop("move",None)
            return
        if not pointing or self.side not in hands:
            return
        hand = hands[self.side]
        x,y = hand[9][:2]
        if self.origin is None:
            self.origin = x,y
        dx,dy = event.get("move",(0,0))
        if p["Edge speed"]:
            radius = {"Full":135,"Small":80,"Very small":45}[p["Reach"]]
            ex,ey = x-self.origin[0],y-self.origin[1]
            distance = hypot(ex,ey)
            if distance > radius:
                step = p["Edge speed"]*dt*min(1,(distance-radius)/30)/distance
                dx,dy = dx+ex*step,dy+ey*step
        if not dx and not dy:
            return
        axis = p["Axis"]
        if axis == "Dominant":
            if abs(dx)>abs(dy)*1.7 or abs(dy)>abs(dx)*1.7 or not self.lock:
                self.lock = "Horizontal" if abs(dx)>abs(dy) else "Vertical"
            axis = self.lock
        gain = {"Full":1,"Small":1.65,"Very small":2.7}[p["Reach"]]
        event["move"] = [0 if axis=="Vertical" else dx*gain,0 if axis=="Horizontal" else dy*gain]
