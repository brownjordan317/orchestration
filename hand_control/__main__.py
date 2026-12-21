import argparse
from contextlib import closing
import os

from .core.runtime import Runtime
from .accessibility.announcer import Announcer
from .desktop.preview import Preview
from .desktop.pointers import BACKENDS
from .modes import MODES
from .tracking.engines import ENGINES


class Application:
    @staticmethod
    def run(args):
        if args.dashboard or args.overlay:
            from .interface.dashboard import Dashboard
            return Dashboard.run(args)
        with Runtime(args) as runtime, Preview() as preview, closing(Announcer()) as feedback:
            while True:
                view, hands, event = runtime.read()
                runtime.dispatch(event)
                feedback.poll()
                if runtime.active:
                    feedback.observe(runtime.tracker.pipeline, runtime.output)
                command = preview.show(view, hands, runtime.output, runtime.active, runtime.blocked, bool(runtime.recorder))
                if command == "quit":
                    break
                if command == "toggle":
                    runtime.enable(not runtime.active)
                if command == "record":
                    runtime.record(runtime.recorder is None)

    @classmethod
    def main(cls):
        parser = argparse.ArgumentParser(prog="hand-control")
        parser.add_argument("--engine", choices=ENGINES, default="docker")
        parser.add_argument("--camera", type=int, default=0)
        parser.add_argument("--mode", choices=MODES)
        parser.add_argument("--gain", type=float)
        parser.add_argument("--profile", default="", help="Pin a named profile instead of auto switching")
        parser.add_argument("--enable", action="store_true")
        parser.add_argument("--dashboard", action="store_true")
        parser.add_argument("--overlay", action="store_true")
        parser.add_argument("--record", action="store_true", help="Record local landmarks and events only")
        parser.add_argument("--backend", choices=BACKENDS,
                            default="uinput" if os.getenv("WAYLAND_DISPLAY") else "pynput")
        args = parser.parse_args()
        if args.gain is not None and not 0 < args.gain <= 20:
            parser.error("gain must be positive and at most 20")
        try:
            cls.run(args)
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    Application.main()
