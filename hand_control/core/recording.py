import json
import os
from datetime import datetime
from pathlib import Path

from .pipeline import Pipeline
from ..paths import RECORDINGS


class Recording:
    """Opt-in local JSONL. Camera pixels and foreground app names are excluded."""

    def __init__(self, path=None):
        self.path = Path(path) if path else RECORDINGS / datetime.now().strftime("%Y%m%d-%H%M%S-%f.jsonl")
        self.path.parent.mkdir(exist_ok=True, parents=True)
        self.file = os.fdopen(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w")
        self.pipeline = None

    def append(self, tracker, event, latency, active, gain):
        pipeline = tracker.pipeline
        if pipeline is not self.pipeline:
            self.pipeline = pipeline
            self.file.write(json.dumps({"format": 1, "mode": pipeline.name, "settings": pipeline.settings,
                                        "gain": gain})+"\n")
        row = {"time": pipeline.now, "extent": getattr(tracker, "extent", (640, 480)), "detections": tracker.detections,
               "scores": pipeline.identity.scores, "state": pipeline.manager.state.value,
               "event": event, "active": active, "inference_ms": tracker.inference_ms, "latency_ms": latency}
        self.file.write(json.dumps(row, separators=(",", ":"))+"\n")

    def close(self):
        self.file.close()


class Replay:
    """Recompute events only. There is no OS output backend in this path."""

    def __init__(self, path, settings=None):
        self.path = Path(path)
        self.settings = settings

    def frames(self):
        pipeline = None
        with self.path.open() as stream:
            for line in stream:
                row = json.loads(line)
                if row.get("format") == 1:
                    settings = self.settings if self.settings is not None else row["settings"]
                    pipeline = Pipeline(row["mode"], settings)
                    continue
                if pipeline is None:
                    raise ValueError("Recording must begin with a settings header.")
                hands, event = pipeline.process(row["detections"], row["time"])
                yield row, hands, event, pipeline.manager.state.value
