from ..session import TrackingSession
from .base import Tracker


class NativeTracker(Tracker):
    def __enter__(self):
        from ..detector import HandTracker
        self.tracker = HandTracker()
        self.session = TrackingSession(self.tracker)
        return self

    def detect(self, frame):
        return self.session.process(frame)

    def __exit__(self, *exc):
        self.tracker.__exit__(*exc)
