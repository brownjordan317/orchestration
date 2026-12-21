import math
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from threading import Condition, Thread
from time import monotonic
from tempfile import TemporaryDirectory


class Chimes:
    NOTES = {
        "Bell": [(880, .22)],
        "Pop": [(490, .09)],
        "Rise": [(523, .09), (784, .16)],
        "Fall": [(784, .09), (523, .16)],
        "Double tap": [(690, .06), (0, .05), (690, .07)],
        "Soft click": [(320, .055)],
    }

    def __init__(self):
        self.folder = TemporaryDirectory(prefix="hand-control-")

    def path(self, name):
        path = Path(self.folder.name) / (name + ".wav")
        if not path.exists():
            rate = 24000
            data = bytearray()
            for hz, duration in self.NOTES[name]:
                for n in range(int(duration * rate)):
                    t = n / rate
                    envelope = min(1, t * 240) * (1-t/duration)**2
                    sample = math.sin(2 * math.pi * hz * t)
                    data.extend(struct.pack("<h", int(9500 * envelope * sample)))
            with wave.open(str(path), "wb") as stream:
                stream.setparams((1, 2, rate, 0, "NONE", ""))
                stream.writeframes(data)
        return str(path)


class AudioChannel:
    """Run the host player off the frame loop. Only the latest cue can wait."""

    def __init__(self, speech, error):
        self.error = error
        self.condition = Condition()
        self.pending = self.failure = None
        self.closed = False
        self.worker = None
        if speech:
            self.tools = ("say",) if sys.platform == "darwin" else ("spd-say", "espeak-ng", "espeak")
        else:
            self.tools = ("afplay",) if sys.platform == "darwin" else ("pw-play", "paplay", "aplay")

    def play(self, value):
        with self.condition:
            if self.closed:
                return
            self.pending = value, monotonic()
            if self.worker is None:
                self.worker = Thread(target=self.run, daemon=True, name="gesture-audio")
                self.worker.start()
            self.condition.notify()

    def run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.pending is not None)
                if self.closed:
                    return
                value, queued = self.pending
                self.pending = None
            if monotonic() - queued > 1.5:
                continue
            message = self.output(value)
            if message:
                with self.condition:
                    self.failure = message

    def output(self, value):
        for tool in self.tools:
            path = shutil.which(tool)
            if not path:
                continue
            args = [path, "-w", value] if tool == "spd-say" else [path, value]
            try:
                process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                continue
            deadline = monotonic() + 5
            while process.poll() is None:
                if self.closed or monotonic() >= deadline:
                    process.kill()
                    try:
                        process.wait(timeout=.25)
                    except subprocess.TimeoutExpired:
                        pass
                    return None if self.closed else "Audio playback timed out."
                with self.condition:
                    self.condition.wait_for(lambda: self.closed, timeout=.04)
            if process.returncode == 0:
                return None
        return "Audio unavailable. Check the output device and " + " or ".join(self.tools) + "."

    def poll(self):
        with self.condition:
            message, self.failure = self.failure, None
        if message:
            self.error(message)

    def close(self):
        with self.condition:
            self.closed = True
            self.pending = None
            self.condition.notify()
        if self.worker:
            self.worker.join(timeout=.4)
