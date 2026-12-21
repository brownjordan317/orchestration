import time


class TrackingSession:
    def __init__(self, tracker):
        self.tracker = tracker
        self.last = -1

    def process(self, frame):
        self.last = max(self.last + 1, time.monotonic_ns() // 1_000_000)
        return self.tracker.detect(frame, self.last)
