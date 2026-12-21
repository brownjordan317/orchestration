from math import dist
from time import monotonic
from threading import Event, RLock, Thread


class Safety:
    """Fail closed when frames stop, a button times out or the user takes over."""

    def __init__(self, runtime):
        self.runtime = runtime
        self.lock = RLock()
        self.stop = Event()
        self.message = ""
        self.reset()
        self.worker = Thread(target=self.watch, daemon=True)
        self.worker.start()

    def reset(self):
        self.last = monotonic()
        self.since = self.position = None
        self.override_until = 0
        self.expected = []

    def pause(self, message):
        with self.lock:
            self.runtime.active = False
            self.message = message
            if self.runtime.pointer:
                self.runtime.pointer.pause()
            self.reset()

    def watch(self):
        while not self.stop.wait(.08):
            with self.lock:
                r = self.runtime
                if not r.active or not r.pointer:
                    continue
                now = monotonic()
                if r.pointer.held and now-self.last > .5:
                    self.pause("Tracking stalled. Button released and input paused.")
                elif self.since is not None and now-self.since > r.tracker.pipeline.access["Hold limit"]:
                    self.pause("Hold time limit reached. Button released and input paused.")

    def takeover(self, position, now):
        # macOS can report a posted cursor move one or more frames later.
        self.expected = [(end, until) for end, until in self.expected if now <= until]
        if self.position is None or dist(position, self.position) <= 3:
            return False
        for index, (end, _) in enumerate(self.expected):
            if dist(position, end) <= 3:
                del self.expected[:index+1]
                return False
        return True

    def emit(self, output, prefs, now):
        with self.lock:
            pointer = self.runtime.pointer
            if not self.runtime.active or not pointer:
                return False
            self.last = now
            mouse = getattr(pointer, "mouse", None) if prefs["Mouse override"] else None
            if mouse:
                position = tuple(mouse.position)
                if self.takeover(position, now):
                    self.expected.clear()
                    self.override_until = now + 1.5
                    pointer.pause()
                    self.since = None
                self.position = position
                if now < self.override_until:
                    return False
            pointer.emit(output)
            if mouse and "move" in output and not pointer.wait_for_release:
                end = tuple(a + b for a, b in zip(position, output["move"]))
                actual = tuple(mouse.position)
                if actual == position and end != position:
                    self.expected.append((end, now + .18))
                self.position = actual
            self.since = (self.since or now) if pointer.held else None
            return True

    def close(self):
        self.stop.set()
        self.worker.join(timeout=1)
