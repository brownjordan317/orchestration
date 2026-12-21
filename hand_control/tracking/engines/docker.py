import json
import subprocess

import cv2

from .base import Tracker


class DockerTracker(Tracker):
    def __enter__(self):
        command = ["docker", "run", "--rm", "-i", "--network=none",
                   "--platform=linux/amd64", "hand-control:local"]
        self.proc = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            if self.receive() != "landmarks-v2":
                raise RuntimeError("Outdated tracking image. Run make build.")
        except BaseException:
            self.close()
            raise
        return self

    def receive(self):
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("Tracker exited. Check Docker and run make build.")
        return json.loads(line)

    def detect(self, frame):
        ok, jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            raise RuntimeError("Camera frame encoding failed")
        self.proc.stdin.write(len(jpeg).to_bytes(4, "big") + jpeg.tobytes())
        self.proc.stdin.flush()
        return self.receive()

    def abort(self):
        proc = getattr(self, "proc", None)
        if proc and proc.poll() is None:
            proc.kill()

    def close(self):
        with self.proc:
            self.proc.stdin.close()

    def __exit__(self, *exc):
        self.close()
