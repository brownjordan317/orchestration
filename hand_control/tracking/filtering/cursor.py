from math import exp, hypot


class CursorFilter:
    """Velocity-sensitive low pass with bounded, non-accumulating prediction."""

    def __init__(self, comfort):
        self.comfort = comfort
        self.position = None
        self.lead = (0., 0.)

    def apply(self, tip, speed, dt):
        if self.position is None:
            self.position = tip
            return tip
        blend = min(1., speed/430)
        tau = self.comfort.smoothing_ms * (.15 + .85*(1-blend)) / 1000
        alpha = 1-exp(-dt/tau) if tau else 1.
        delta = tuple(alpha*(p-q) for p, q in zip(tip, self.position))
        self.position = tuple(p+d for p, d in zip(self.position, delta))
        factor = min(self.comfort.prediction_ms*blend/(dt*1000), 6/max(.001, hypot(*delta)))
        self.lead = tuple(d*factor for d in delta)
        return tuple(p+d for p, d in zip(self.position, self.lead))
