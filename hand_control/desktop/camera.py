from contextlib import AbstractContextManager
from time import monotonic
from threading import Condition, Thread

import cv2


class Camera(AbstractContextManager):
    def __init__(self, index):
        self.capture = cv2.VideoCapture(index)
        self.capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self.capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.condition = Condition()
        self.latest = None
        self.stopped = False
        self.thread = Thread(target=self.capture_loop, daemon=True)
        self.thread.start()

    def capture_loop(self):
        try:
            while not self.stopped:
                ok, frame = self.capture.read()
                if not ok:
                    break
                with self.condition:
                    self.latest = (frame, monotonic())
                    self.condition.notify()
        finally:
            self.capture.release()
            with self.condition:
                self.stopped = True
                self.condition.notify_all()

    def read(self):
        with self.condition:
            self.condition.wait_for(lambda: self.latest is not None or self.stopped, timeout=5)
            if self.latest is None:
                raise RuntimeError("No camera frame. Check permissions and --camera.")
            (frame, self.captured), self.latest = self.latest, None
            return frame

    def request_stop(self):
        with self.condition:
            self.stopped = True
            self.condition.notify_all()

    def __exit__(self, *exc):
        self.request_stop()
        self.thread.join(timeout=2)
