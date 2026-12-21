from copy import deepcopy
from time import monotonic

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QProgressBar,
                               QPushButton, QSpinBox, QVBoxLayout, QWidget, QTabBar, QStackedWidget)

from .controls.art import Art
from .controls.split import AdaptiveSplit
from .builder import GestureBuilder
from .builder.practice import PracticePanel
from .access.controller import AccessController
from ..accessibility.audio import GestureAudio
from ..accessibility.preferences import Preferences
from ..core.backups import Backups
from .settings import Settings
from .theme import Theme
from .visuals import Overlay, Skeleton
from ..core.configuration import Configuration
from ..core.runtime import Runtime
from ..core.calibration import Calibration
from ..gestures.modifier_families import ModifierFamilies
from ..core.recording import Replay
from ..modes import MODES
from ..paths import RECORDINGS


class Dashboard(QMainWindow):
    def __init__(self, args):
        super().__init__()
        self.args = args
        self.config = Configuration(args.mode, args.gain, args.profile)
        self.runtime = self.calibration = self.replay = None
        self.collecting = False
        self.overlay = Overlay()
        self.last_status = self.flash_until = 0
        self.flash = ""
        self.setWindowTitle("Hand Control")
        self.resize(1170, 795)
        self.setMinimumSize(600, 580)
        root = QWidget()
        self.setCentralWidget(root)
        page = QVBoxLayout(root)
        page.setContentsMargins(25, 20, 25, 16)
        page.setSpacing(16)
        self.page_layout = page
        self.header = QGridLayout()
        page.addLayout(self.header)
        self.brand = self.label("Hand Control", "brand")
        self.header.addWidget(self.brand,0,0)
        self.status = self.label("OFFLINE", "status")
        self.header.addWidget(self.status,0,1)
        self.tabs = QTabBar()
        self.tabs.setAccessibleName("Main navigation")
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setMinimumWidth(170)
        self.tabs.addTab("Tracking")
        self.tabs.addTab("Gesture library")
        self.tabs.addTab("Accessibility")
        for i, tip in enumerate(("Preview the camera and turn on pointer control.",
                                 "Explore, edit and practice your gestures.",
                                 "Adjust hand use, movement, display and audio.")):
            self.tabs.setTabIcon(i,Art.icon(self.tabs.tabText(i)))
            self.tabs.setTabToolTip(i,tip)
        self.camera_bar = QWidget()
        top = QHBoxLayout(self.camera_bar)
        top.setContentsMargins(0,0,0,0)
        self.camera_label = self.label("Camera","muted")
        top.addWidget(self.camera_label)
        self.camera = QSpinBox()
        self.camera.setAccessibleName("Camera number")
        self.camera.setRange(0, 31)
        self.camera.setValue(args.camera)
        top.addWidget(self.camera)
        self.start = self.button(top, "Start camera", self.toggle_camera, True)
        self.enable = self.button(top, "Enable input", self.toggle_input)
        self.enable.setEnabled(False)
        self.header.setColumnStretch(2,1)
        self.header.addWidget(self.camera_bar,0,3)
        self.header.addWidget(self.tabs,0,2)
        self.pages = QStackedWidget()
        self.tracking_page = QWidget()
        self.pages.addWidget(self.tracking_page)
        self.library = None
        page.addWidget(self.pages, 1)
        body = QVBoxLayout(self.tracking_page)
        body.setContentsMargins(0,0,0,0)
        self.tracking_split = AdaptiveSplit(("Tracking","Sensitivity"),(6,5),960)
        self.tracking_split.tabs.setTabText(1,"Control settings")
        body.addWidget(self.tracking_split)
        left, right = [self.tracking_split.column(i) for i in range(2)]
        left.setSpacing(12)
        right.setSpacing(12)
        tools = self.row(left)
        tools.addWidget(self.label("Tracking", "heading"))
        tools.addStretch()
        self.video = QCheckBox("Video")
        self.video.setChecked(True)
        self.video.toggled.connect(self.change_video)
        tools.addWidget(self.video)
        self.ring = QCheckBox("Cursor ring")
        self.ring.setChecked(args.overlay)
        self.ring.toggled.connect(lambda on: self.overlay.hide() if not on else None)
        tools.addWidget(self.ring)
        self.screen = Skeleton()
        left.addWidget(self.screen, 1)
        self.legend = self.label("Left hand   —     /     Right hand   —", "muted")
        left.addWidget(self.legend)
        panel = QFrame()
        panel.setObjectName("panel")
        metrics = QHBoxLayout(panel)
        self.numbers = []
        for name in ("Frames/s", "Inference", "Dispatch p95", "Last gap"):
            column = QVBoxLayout()
            value = self.label("—", "number")
            self.numbers.append(value)
            column.addWidget(value)
            column.addWidget(self.label(name, "muted"))
            metrics.addLayout(column)
        left.addWidget(panel)
        controls = self.row(left)
        self.record = self.button(controls, "Record landmarks", self.toggle_record)
        self.record.setEnabled(False)
        self.play = self.button(controls, "Replay file", self.toggle_replay)
        self.calibrate = self.button(controls, "Calibrate", self.start_calibration)
        self.calibrate.setEnabled(False)
        self.prompt = self.label("Use the camera preview to check gestures before enabling input.", "muted")
        self.prompt.setWordWrap(True)
        left.addWidget(self.prompt)
        self.progress = QProgressBar()
        self.progress.setRange(0, 24)
        self.progress.setTextVisible(False)
        self.progress.hide()
        left.addWidget(self.progress)
        bar = self.row(right)
        bar.addWidget(self.label("Control settings", "heading"))
        bar.addStretch()
        self.auto = QCheckBox("Auto profiles")
        self.auto.setChecked(self.config.auto)
        bar.addWidget(self.auto)
        profile = self.row(right)
        self.profiles = QComboBox()
        self.profiles.setAccessibleName("Active profile")
        self.profiles.setEditable(True)
        self.profiles.setInsertPolicy(QComboBox.NoInsert)
        self.profiles.setToolTip("Enter an app bundle identifier, X11 class, Windows executable or profile name.")
        self.profiles.activated.connect(self.load_profile)
        profile.addWidget(self.profiles, 1)
        self.button(profile, "New profile", self.new_profile)
        self.button(profile, "Reload", self.reload)
        choices = self.row(right)
        choices.addWidget(self.label("Mode", "muted"))
        self.mode = QComboBox()
        self.mode.setAccessibleName("Control mode")
        self.mode.addItems(list(MODES))
        choices.addWidget(self.mode, 1)
        choices.addWidget(self.label("Gain", "muted"))
        self.gain = QDoubleSpinBox()
        self.gain.setAccessibleName("Pointer gain")
        self.gain.setRange(.1, 20)
        self.gain.setSingleStep(.1)
        choices.addWidget(self.gain)
        self.settings = Settings()
        self.mode.currentTextChanged.connect(self.settings.select_mode)
        self.settings.setCurrentIndex(0)
        right.addWidget(self.settings, 1)
        footer = self.row(right)
        self.effective = self.label("", "muted")
        self.effective.setWordWrap(True)
        footer.addWidget(self.effective, 1)
        self.button(footer, "Apply && save", self.apply, True)
        self.notice = self.label("Local processing   ·   No video saved   ·   Esc pauses input", "muted")
        self.notice.setWordWrap(True)
        page.addWidget(self.notice)
        self.details = [panel,self.legend,self.record,self.play]
        self.rehearsal = PracticePanel()
        self.pages.addWidget(self.rehearsal)
        self.rehearsal.fitted.connect(lambda mapping: self.library.set_finger_modifiers(
            {ModifierFamilies.FIELD:mapping}))
        self.rehearsal.finished.connect(self.finish_practice)
        self.access = AccessController(self)
        self.pages.addWidget(self.access.page)
        self.reload()
        self.tabs.currentChanged.connect(self.switch_tab)
        self.escape = QShortcut(QKeySequence("Escape"), self)
        self.escape.activated.connect(self.pause)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(15)
        if args.enable or args.record or args.overlay:
            QTimer.singleShot(0, self.toggle_camera)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self,"camera_bar"):
            self.arrange_header()

    def arrange_header(self):
        scale = max(1, self.fontMetrics().height()/17)
        narrow = self.width() < 1120*scale
        tiny = self.width() < 780*scale
        self.page_layout.setContentsMargins(*(12,10,12,10) if narrow else (25,20,25,16))
        self.page_layout.setSpacing(9 if narrow else 16)
        self.brand.setVisible(not tiny)
        self.camera_label.setVisible(not tiny)
        self.header.addWidget(self.tabs,1 if narrow else 0,0 if narrow else 2,1,4 if narrow else 1)
        self.tracking_split.arrange()

    @staticmethod
    def label(text, name):
        label = QLabel(text)
        label.setObjectName(name)
        label.setTextFormat(Qt.PlainText)
        return label

    @staticmethod
    def row(parent):
        row = QHBoxLayout()
        row.setSpacing(10)
        parent.addLayout(row)
        return row

    @staticmethod
    def button(layout, text, fn, primary=False):
        button = QPushButton(text)
        if primary:
            button.setObjectName("primary")
        if text in Art.NAMES:
            help_text = {"Start camera":"Start a local preview. Desktop input stays off.",
                         "Enable input":"Allow gestures to control the desktop. Escape pauses input.",
                         "Calibrate":"Measure comfortable hand movement with the camera.",
                         "Record landmarks":"Record hand coordinates for replay. No video is stored.",
                         "Replay file":"Review a saved gesture recording without desktop input.",
                         "Apply && save":"Save this profile and apply it to the current session."}
            Art.decorate(button,text,help_text.get(text,""),18,primary)
        button.clicked.connect(fn)
        layout.addWidget(button)
        return button

    def change_video(self, checked):
        self.screen.video = checked
        self.screen.update()

    def reload(self):
        if self.config.poll(True) and self.runtime:
            self.runtime.configure()
        self.profiles.clear()
        self.profiles.addItems(["Default"] + sorted(self.config.apps.keys()-{"*"}))
        self.profiles.setCurrentText(self.config.profile or "Default")
        self.load_profile()
        if self.config.error:
            self.notice.setText(self.config.error)

    def load_profile(self, *_):
        name = self.profiles.currentText()
        item = self.config.apps.get("*" if name == "Default" else name, {})
        selected = item.get("bindings", self.config.config)
        self.settings.load(selected)
        self.access.appearance(Preferences.load(selected))
        self.mode.setCurrentText(item.get("mode", self.config.default_mode or self.config.apps.get("*", {}).get("mode", "mouse")))
        self.gain.setValue(item.get("gain", self.config.default_gain or self.config.apps.get("*", {}).get("gain", 3.)))
        self.effective.setText(f"Active   {self.config.profile or 'Default'}  /  {self.config.mode}")

    def new_profile(self):
        self.profiles.setEditText("")
        self.profiles.setFocus()
        self.auto.setChecked(False)
        self.notice.setText("Enter an application identifier or a manual profile name, then apply. Select Auto profiles to follow the foreground app.")

    def preview_sound(self, action, sound):
        prefs = Preferences.load(self.library.settings.original)
        self.library.message.setText("Choose Tone or Tone and speech under Accessibility → Display & audio to hear chimes."
                                     if prefs["Feedback"] in ("Speech", "Off") else "Chime preview · " + action)
        self.access.feedback.announce(action, prefs | {"Feedback":"Tone"}, sound)

    def start_practice(self, config, recipe, learned=None):
        self.pause()
        self.access.end()
        origin = self.pages.currentWidget()
        self.practice_camera = not self.runtime
        if not self.runtime:
            self.toggle_camera()
        if not self.runtime:
            origin.message.setText(self.notice.text())
            return
        self.practice_origin = origin
        phase = self.library.preview.phase if learned is None else None
        self.rehearsal.begin(self.library.mode if learned is None else "mouse", config, recipe, learned, phase)
        self.rehearsal.mirror.video = self.screen.video
        self.runtime.practice = True
        self.pages.setCurrentWidget(self.rehearsal)
        self.rehearsal.back.setFocus()

    def finish_practice(self, stop_camera=True):
        if not self.rehearsal.session:
            return
        self.rehearsal.session = None
        self.rehearsal.mirror.show_frame(None, {})
        if self.runtime:
            self.runtime.practice = False
        self.pages.setCurrentWidget(self.practice_origin)
        if self.practice_camera and stop_camera and self.runtime:
            self.stop()

    def switch_tab(self, index):
        self.finish_practice()
        if index != 2:
            self.access.end()
        if index == 0:
            self.access.appearance(Preferences.load(self.settings.original))
            self.pages.setCurrentWidget(self.tracking_page)
            self.enable.setEnabled(self.runtime is not None and not self.calibration)
            return
        if self.calibration or self.replay:
            self.notice.setText("Stop the camera or finish calibration and replay before editing.")
            self.tabs.setCurrentIndex(0)
            return
        self.pause()
        try:
            config = self.settings.value()
            if index==2:
                self.enable.setEnabled(False)
                self.access.open()
                return
        except ValueError as error:
            self.notice.setText(str(error))
            self.tabs.setCurrentIndex(0)
            return
        mode, profile = self.mode.currentText(), self.profiles.currentText()
        if (self.library is None or self.library.mode != mode or self.library.profile != profile
                or self.library.settings.value() != config):
            if self.library is not None:
                self.pages.removeWidget(self.library)
                self.library.deleteLater()
            self.library = GestureBuilder(self.pages, config, mode, profile)
            self.library.staged.connect(self.settings.load)
            self.library.saved.connect(self.save_library)
            self.library.practice.connect(self.start_practice)
            self.library.sound_preview.connect(self.preview_sound)
            self.pages.addWidget(self.library)
            if Preferences.load(config)["Reduced motion"]:
                self.library.toggle()
                self.library.preview.phase = .59
                for _, clip, _ in self.library.cards:
                    clip.phase = .59
                self.library.animate()
        self.enable.setEnabled(False)
        self.pages.setCurrentWidget(self.library)

    def save_library(self, config):
        self.settings.load(config)
        self.apply()

    def apply(self):
        try:
            if self.config.version != tuple(p.stat().st_mtime_ns for p in (self.config.bindings, self.config.profiles)):
                raise ValueError("Settings changed on disk. Reload before saving.")
            config = self.settings.value()
            profiles = deepcopy(self.config.apps)
            name = self.profiles.currentText().strip()
            if not name or name == "*":
                raise ValueError("Choose a profile name or select Default.")
            item = {"mode": self.mode.currentText(), "gain": self.gain.value()}
            if name == "Default":
                profiles["*"] = item
                default = config
            else:
                profiles[name] = dict(item, bindings=config)
                default = self.config.config
            if name != "Default" and not self.auto.isChecked():
                profiles.setdefault("*",{})["selected"] = name
            elif "*" in profiles:
                profiles["*"].pop("selected",None)
            self.config.validate(default, profiles)
            Backups.save(self.config)
            if name == "Default":
                self.config.write(self.config.bindings, config)
                self.config.default_gain = self.config.default_mode = None
            self.config.write(self.config.profiles, profiles)
            self.config.auto = self.auto.isChecked()
            self.config.manual = "" if self.auto.isChecked() or name == "Default" else name
            self.config.poll(True)
            if self.runtime:
                self.runtime.configure()
            if self.profiles.findText(name) < 0:
                self.profiles.addItem(name)
            self.effective.setText(f"Active   {self.config.profile or 'Default'}  /  {self.config.mode}")
            if self.library is not None and self.library.profile == name:
                self.library.baseline = deepcopy(config)
                self.library.undo.hide()
                self.library.message.setText(f"Saved bindings for {name}.")
            self.notice.setText(f"Saved {name}. Changes are active without restarting.")
            return True
        except (ValueError, OSError, TypeError) as error:
            self.notice.setText(str(error))

    def toggle_camera(self):
        if self.access.retry:
            self.access.retry = False
            self.start.setText("Start camera")
            self.notice.setText("Camera retry cancelled.")
            return
        if self.runtime:
            self.stop()
            return
        self.args.camera = self.camera.value()
        self.args.enable = bool(self.args.enable and self.tabs.currentIndex()==0)
        self.status.setText("STARTING")
        self.start.setEnabled(False)
        self.play.setEnabled(False)
        self.status.repaint()
        try:
            self.config.poll(True)
            self.runtime = Runtime(self.args, self.config, background=True).__enter__()
            self.timer.setInterval(5)
            self.args.enable = self.args.record = False
            self.start.setText("Stop camera")
            self.camera.setEnabled(False)
            self.enable.setEnabled(self.tabs.currentIndex() == 0)
            self.enable.setText("Pause input" if self.runtime.active else "Enable input")
            self.record.setEnabled(True)
            self.record.setText("Stop recording" if self.runtime.recorder else "Record landmarks")
            self.calibrate.setEnabled(True)
            self.play.setEnabled(False)
            self.last_frame = monotonic()
            if self.runtime.blocked:
                self.notice.setText("Input blocked. Check "+self.runtime.blocked+" permission for the launcher.")
            else:
                self.notice.setText("Preview stays local. Stop the camera to change its index or replay a recording.")
        except Exception as error:
            self.stop()
            self.notice.setText(str(error))
        finally:
            self.start.setEnabled(True)

    def stop(self):
        self.finish_practice(False)
        self.access.lens.hide()
        self.access.training = None
        self.timer.setInterval(80)
        if self.runtime:
            self.runtime.__exit__(None, None, None)
            self.runtime = None
        self.overlay.hide()
        if self.replay is not None:
            self.replay.close()
        self.calibration = self.replay = None
        self.collecting = False
        self.camera.setEnabled(True)
        self.start.setText("Start camera")
        self.start.setEnabled(True)
        self.enable.setText("Enable input")
        self.record.setText("Record landmarks")
        self.play.setText("Replay file")
        self.play.setEnabled(True)
        self.calibrate.setText("Calibrate")
        self.progress.hide()
        for button in (self.record, self.enable, self.calibrate):
            button.setEnabled(False)
        for label in self.numbers:
            label.setText("—")
        self.screen.wheel = None
        self.screen.show_frame(None, {}, "Camera off")
        self.flash_until = 0
        self.status.setText("OFFLINE")
        self.legend.setText("Left hand   —     /     Right hand   —")
        self.prompt.setText("Use the camera preview to check gestures before enabling input.")

    def pause(self):
        self.finish_practice()
        if self.runtime and self.runtime.active:
            self.toggle_input()

    def toggle_input(self):
        self.runtime.enable(not self.runtime.active)
        self.enable.setText("Pause input" if self.runtime.active else "Enable input")
        if self.runtime.blocked:
            self.notice.setText("Input blocked. Check "+self.runtime.blocked+" permissions for this launcher.")

    def toggle_record(self):
        try:
            self.runtime.record(not self.runtime.recorder)
            self.record.setText("Stop recording" if self.runtime.recorder else "Record landmarks")
            self.notice.setText(str(self.runtime.recorder.path) if self.runtime.recorder else "Landmark recording saved.")
        except OSError as error:
            self.notice.setText(str(error))

    def start_calibration(self):
        if self.calibration is None:
            self.pause()
            self.calibration = Calibration(self.settings.value())
            self.enable.setEnabled(False)
            self.progress.show()
            self.progress.setValue(0)
            self.calibrate.setText("Capture pose")
            self.prompt.setText(f"1 / {len(self.calibration.STEPS)}    "+self.calibration.step[0])
        else:
            self.collecting = True
            self.sample_start = monotonic() + 1.5
            self.calibrate.setEnabled(False)

    def sample(self, hands):
        c = self.calibration
        if monotonic() < self.sample_start:
            self.prompt.setText(f"Get ready   ·   {c.step[0]}")
            return
        self.prompt.setText(f"Hold steady   ·   {c.step[0]}")
        try:
            complete = c.add(hands)
        except ValueError as error:
            self.collecting = False
            self.calibrate.setEnabled(True)
            self.notice.setText(str(error))
            return
        self.progress.setValue(len(c.samples))
        if not complete:
            return
        self.collecting = False
        self.calibrate.setEnabled(True)
        if len(c.values) < len(c.STEPS):
            self.prompt.setText(f"{len(c.values)+1} / {len(c.STEPS)}    {c.step[0]}")
            return
        settings, gain = c.result()
        config = self.settings.value()
        config["Comfort"].update(settings)
        self.settings.load(config)
        self.gain.setValue(gain)
        self.settings.setCurrentIndex(0)
        self.calibration = None
        self.progress.hide()
        self.enable.setEnabled(True)
        self.calibrate.setText("Calibrate")
        self.prompt.setText("Calibration ready. Review the sliders and use Apply & save.")
        self.notice.setText("Calibration complete. Input remains paused.")

    def toggle_replay(self):
        if self.replay:
            self.stop()
            return
        filename, _ = QFileDialog.getOpenFileName(self, "Replay landmarks", str(RECORDINGS), "Landmarks (*.jsonl)")
        if filename:
            self.timer.setInterval(5)
            self.replay = Replay(filename).frames()
            self.next_frame = monotonic()
            self.previous_time = None
            self.start.setEnabled(False)
            self.play.setText("End replay")
            self.status.setText("REPLAY")
            self.prompt.setText("Replay is offline. No input events are sent.")

    def tick(self):
        try:
            self.access.feedback.poll()
            if self.replay:
                if monotonic() >= self.next_frame:
                    row, hands, event, state = next(self.replay)
                    self.screen.show_frame(None, hands, state, row.get("extent", (640, 480)))
                    self.legend.setText(str(event)[:90])
                    self.next_frame = monotonic() + min(.25, max(.001, row["time"]-(self.previous_time or row["time"])))
                    self.previous_time = row["time"]
                return
            r = self.runtime
            if not r:
                if self.access.retry and monotonic()>=self.access.next_retry:
                    self.access.retry = False
                    self.args.enable = False
                    self.toggle_camera()
                return
            result = r.read()
            if result is None:
                elapsed = monotonic() - max(self.last_frame, r.camera.started)
                if elapsed > (3 if r.camera.ready else 25):
                    raise RuntimeError("Tracking timed out. Check the camera and tracking engine.")
                if elapsed > .35 and r.pointer and r.pointer.held:
                    r.safety.pause("Tracking stalled. Button released and input paused.")
                if not r.camera.ready:
                    self.status.setText("STARTING")
                return
            view, hands, event = result
            self.last_frame = monotonic()
            if self.rehearsal.session:
                session = self.rehearsal.session
                was_successful = session.success
                self.rehearsal.tick(view, r.tracker.detections, self.last_frame)
                if session.success and not was_successful and not self.rehearsal.fitting:
                    pipeline = session.pipeline
                    key = GestureAudio.key(pipeline.name, session.recipe)
                    sound = pipeline.settings.get("Gesture chimes", {}).get(key, "Profile default")
                    self.access.feedback.announce(session.recipe["Action"], pipeline.access, sound)
                self.status.setText("PRACTICE")
                return
            r.dispatch(event)
            event = r.output
            self.access.tick(r,self.last_frame)
            p = r.tracker.pipeline
            if self.collecting:
                self.sample(r.tracker.hands)
            if self.ring.isChecked() and r.active:
                self.overlay.refresh(p)
            else:
                self.overlay.hide()
            now = monotonic()
            if any(k in event for k in ("mac", "window", "shortcut", "navigate", "click")):
                if "mac" in event:
                    self.flash = {"right": "Next Space", "left": "Previous Space",
                                  "up": "Mission Control", "down": "App Exposé"}[event["mac"]]
                else:
                    self.flash = next(f"{k}  {event[k]}" for k in ("window", "shortcut", "navigate", "click") if k in event)
                self.flash_until = now+.55
            wheel = getattr(p.mode, "wheel", None)
            self.screen.wheel = (wheel.selection or "center") if wheel else None
            detail = r.output.get("feedback", p.manager.state.value)
            self.screen.show_frame(view, hands, self.flash if now < self.flash_until else detail)
            if now-self.last_status > .2:
                self.status.setText(("ACTIVE" if r.active else "PREVIEW") + ("  •  REC" if r.recorder else ""))
                self.last_status = now
                summary = r.metrics.summary()
                for label, key in zip(self.numbers, ("fps", "inference_ms", "p95_ms", "gap_ms")):
                    value = summary[key]
                    label.setText("—" if value is None else str(value)+("" if key == "fps" else " ms"))
                scores = [f"{s} hand   {p.identity.scores[s]:.0%}" if s in p.identity.scores
                          else f"{s} hand   —" for s in ("Left", "Right")]
                self.legend.setText("      /      ".join(scores) + ("      Uncertain" if p.identity.uncertain else ""))
                self.legend.setToolTip("MediaPipe handedness scores. Identity also uses motion between frames.")
                self.effective.setText(f"Active   {self.config.profile or 'Default'}  /  {self.config.mode}")
                if self.config.error:
                    self.notice.setText(self.config.error)
        except StopIteration:
            self.stop()
            self.notice.setText("Replay complete.")
        except Exception as error:
            self.access.disconnect(error)

    def closeEvent(self, event):
        self.timer.stop()
        self.stop()
        self.access.close()
        self.overlay.close()
        event.accept()

    @classmethod
    def run(cls, args):
        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        app.setStyleSheet(Theme.STYLE)
        window = cls(args)
        window.show()
        app.exec()
