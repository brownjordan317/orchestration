from time import monotonic


class Occlusion:
    """Limit how long a confirmed gesture can survive missing landmarks."""

    def __init__(self, milliseconds, clock=monotonic):
        self.timeout = milliseconds / 1000
        self.clock = clock
        self.clear()

    def clear(self):
        self.since = None

    def expired(self, missing):
        now = self.clock()
        if missing and self.since is None:
            self.since = now
        expired = self.since is not None and now - self.since >= self.timeout
        if not missing or expired:
            self.clear()
        return expired
