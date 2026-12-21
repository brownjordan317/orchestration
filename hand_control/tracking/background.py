from threading import Condition, Thread
from time import monotonic


class BackgroundTracking:
    """Own the camera and detector on one worker. Only the UI routes desktop input."""

    def __init__(self, tracker, camera_factory, index):
        self.tracker = tracker
        self.camera_factory = camera_factory
        self.index = index
        self.condition = Condition()
        self.closed = self.stopped = self.ready = False
        self.packet = self.error = self.camera = None
        self.captured = self.started = monotonic()
        self.generation = 0
        self.worker = Thread(target=self.run, name="hand-inference", daemon=True)
        self.worker.start()

    def run(self):
        try:
            with self.tracker:
                if self.closed:
                    return
                with self.camera_factory(self.index) as camera:
                    self.camera = camera
                    self.started = monotonic()
                    self.ready = True
                    while True:
                        with self.condition:
                            self.condition.wait_for(lambda: self.closed or self.packet is None)
                            if self.closed:
                                return
                            generation = self.generation
                        frame = camera.read()
                        if self.closed:
                            return
                        result = self.tracker.infer(frame)
                        with self.condition:
                            if not self.closed and generation == self.generation:
                                self.packet = camera.captured, result
        except Exception as error:
            self.error = error
        finally:
            self.stopped = True

    def invalidate(self):
        # A profile switch or input toggle must never apply an earlier frame.
        with self.condition:
            self.generation += 1
            self.packet = None
            self.condition.notify()

    def take(self):
        if self.error:
            raise self.error
        with self.condition:
            if self.packet is None:
                return None
            self.captured, result = self.packet
            self.packet = None
            self.condition.notify()
        if monotonic() - self.captured > .4:
            return None
        return result

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify()
        if self.camera and hasattr(self.camera, "request_stop"):
            self.camera.request_stop()
        self.worker.join(timeout=.1)
        if self.worker.is_alive() and hasattr(self.tracker, "abort"):
            self.tracker.abort()
