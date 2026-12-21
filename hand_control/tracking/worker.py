import sys

from .detector import HandTracker
from .session import TrackingSession
from .stream import FrameStream


class TrackingWorker:
    def __init__(self, tracker, stream):
        self.session = TrackingSession(tracker)
        self.stream = stream

    def run(self):
        self.stream.send("landmarks-v2")
        for frame in self.stream:
            self.stream.send(self.session.process(frame))

    @classmethod
    def main(cls):
        with HandTracker() as tracker:
            cls(tracker, FrameStream(sys.stdin.buffer, sys.stdout)).run()


if __name__ == "__main__":
    TrackingWorker.main()
