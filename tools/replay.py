import argparse
import json
from pathlib import Path
from collections import Counter

from hand_control.core.recording import Replay
from hand_control.core.metrics import Metrics
from hand_control.core.evaluation import Evaluation


class Report:
    @staticmethod
    def run():
        parser = argparse.ArgumentParser(description="Replay landmarks without sending mouse or keyboard input.")
        parser.add_argument("file")
        parser.add_argument("--settings", type=Path, help="Compare against another bindings JSON")
        parser.add_argument("--labels", type=Path, help="Map zero-based frame numbers to expected states or commands")
        parser.add_argument("--events", action="store_true")
        args = parser.parse_args()
        config = json.loads(args.settings.read_text()) if args.settings else None
        labels = json.loads(args.labels.read_text()) if args.labels else {}
        counts, metrics, evaluation = Counter(), Metrics(), Evaluation()
        changes = 0
        first = last = None
        for i, (row, hands, event, state) in enumerate(Replay(args.file, config).frames()):
            counts[state] += 1
            changes += event != row["event"]
            last = row["time"]
            if first is None:
                first = last
            evaluation.add(i, last, event, state, row["gain"], labels.get(str(i)))
            metrics.add(last-row["latency_ms"]/1000, row["inference_ms"], event, state=="Occluded", last)
            if args.events:
                print(json.dumps({"frame": i, "state": state, "event": event, "action": evaluation.action(event)}))
        print(json.dumps({"frames": sum(counts.values()), "states": counts, "changed_frames": changes,
                          "rolling": metrics.summary(), "evaluation": evaluation.result(),
                          "duration_seconds": (last-first) if first is not None else 0}, indent=2))


if __name__ == "__main__":
    Report.run()
