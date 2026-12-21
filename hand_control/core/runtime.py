from contextlib import ExitStack
from time import monotonic

from .configuration import Configuration
from ..actions.rotation import Rotation
from ..accessibility.safety import Safety
from ..accessibility.drag import DragLatch
from ..accessibility.inputs.router import InputRouter
from ..accessibility.targets import TargetAssist
from ..paths import ROOT
from .metrics import Metrics
from .recording import Recording
from ..desktop.camera import Camera
from ..desktop.pointers import BACKENDS
from ..tracking.engines import ENGINES
from ..tracking.background import BackgroundTracking


class Runtime:
    """Shared lifecycle for the compact preview and settings dashboard."""

    def __init__(self, args, config=None, *, background=False):
        self.background = background
        self.camera = None
        self.args = args
        self.config = config or Configuration(args.mode, args.gain, args.profile)
        self.stack = ExitStack()
        self.metrics = Metrics()
        self.pointer = self.recorder = self.router = self.safety = None
        self.drag = DragLatch()
        self.target = TargetAssist()
        self.practice = False
        self.output = {}
        self.pause_file = ROOT/"config"/".pause"
        self.pause_stamp = self.stamp()
        self.switch_file = ROOT/"config"/".switch"
        self.switch_stamp = self.stamp(self.switch_file)
        self.active = False
        self.blocked = None

    def stamp(self,path=None):
        try:
            return (path or self.pause_file).stat().st_mtime_ns
        except OSError:
            return None

    def __enter__(self):
        try:
            self.tracker = ENGINES[self.args.engine](self.config.mode, self.config.effective)
            if not self.background:
                self.stack.enter_context(self.tracker)
            self.safety = Safety(self)
            self.stack.callback(self.safety.close)
            self.configure()
            if self.background:
                self.camera = BackgroundTracking(self.tracker, Camera, self.args.camera)
                self.stack.callback(self.camera.close)
            else:
                self.camera = self.stack.enter_context(Camera(self.args.camera))
            if self.args.record:
                self.record(True)
            if self.args.enable:
                self.enable(True)
            return self
        except BaseException:
            self.__exit__(None, None, None)
            raise

    def configure(self):
        if self.background and self.camera:
            self.camera.invalidate()
        if self.pointer:
            self.pointer.pause()
        self.tracker.configure(self.config.mode, self.config.effective)
        self.rotation = Rotation(self.config.effective, self.config.foreground)
        self.drag.reset()
        self.safety.reset()
        if self.router:
            self.router.close()
        self.router = InputRouter(self.tracker.pipeline.access,self.safety.pause)
        self.router.listen(self.active or self.practice)

    def enable(self, enabled):
        if enabled and self.pointer is None:
            try:
                self.pointer = BACKENDS[self.args.backend]()
                self.stack.callback(self.pointer.close)
            except PermissionError as error:
                self.blocked = "Accessibility" if self.args.backend == "pynput" else "/dev/uinput"
                print(error, flush=True)
                return
        self.blocked = None
        self.safety.message = ""
        self.active = enabled
        self.configure()

    def record(self, enabled):
        if enabled and self.recorder is None:
            self.recorder = Recording()
            self.configure()
            print(f"Recording landmarks to {self.recorder.path}", flush=True)
        elif not enabled and self.recorder:
            self.recorder.close()
            self.recorder = None

    def read(self):
        stamp = self.stamp()
        if stamp != self.pause_stamp:
            self.pause_stamp = stamp
            self.safety.pause("Pause requested.")
        if self.safety.message and self.router.listening:
            self.router.listen(False)
            self.drag.reset()
        if self.config.poll():
            self.configure()
        switch = self.stamp(self.switch_file)
        if switch != self.switch_stamp:
            self.switch_stamp = switch
            if self.router.listening:
                self.router.keys.events.put(self.tracker.pipeline.access["Switch action"])
        if self.background:
            result = self.camera.take()
            if result is None:
                return None
            view, hands, event = self.tracker.resolve(result)
        else:
            view, hands, event = self.tracker.process(self.camera.read())
        self.raw_event = event
        event = self.router.process(view,event)
        return view, hands, event

    def dispatch(self, event):
        p = self.tracker.pipeline.access
        tracked = bool(self.tracker.hands) or self.router.present or p["Switch"]!="Off"
        output = self.drag.update(event,monotonic(),p["Sticky drag"],tracked,self.tracker.pipeline.mode.comfort.grace_ms/1000)
        if self.safety.message:
            self.drag.reset()
            output = {"feedback":self.safety.message}
        if "move" in output:
            output["move"] = [round(v*self.config.gain) for v in output["move"]]
        if self.active and not self.practice:
            output = self.rotation.route(output)
        self.output = output
        if self.active and not self.practice:
            if p["Snap radius"] and "move" in output and hasattr(self.pointer,"mouse") and "hold" not in output:
                output["move"] = self.target.adjust(self.pointer.mouse.position,output["move"],p["Snap radius"])
            if not self.safety.emit(output, p, monotonic()):
                self.output = {"feedback": "Physical mouse in use"}
        now = monotonic()
        pipeline = self.tracker.pipeline
        self.metrics.add(self.camera.captured, self.tracker.inference_ms, output,
                         pipeline.manager.state.value == "Occluded", now)
        if self.recorder:
            self.recorder.append(self.tracker, self.raw_event, (now-self.camera.captured)*1000,
                                 self.active, self.config.gain)

    def __exit__(self, *exc):
        try:
            self.active = False
            if self.router:
                self.router.close()
            self.stack.close()
        finally:
            self.record(False)
