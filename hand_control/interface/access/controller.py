from copy import deepcopy
from time import monotonic

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QWidget, QComboBox, QAbstractSpinBox, QLabel, QSlider
from .panel import AccessPanel
from .aids import Scanner, Magnifier
from .feedback import Feedback
from ...accessibility.training import PersonalGestures
from ...accessibility.preferences import Preferences
from ...platforms.startup import Startup
from ...paths import ROOT


class AccessController:
    def __init__(self, window):
        self.w = window
        self.page = AccessPanel()
        self.page.requested.connect(self.request)
        self.feedback = Feedback(self.audio_error)
        self.scanner = Scanner(window)
        self.lens = Magnifier()
        self.training = None
        self.examples = []
        self.last_lens = self.next_retry = 0
        self.retry = False
        self.last_error = ""
        self.style = None
        self.active_profile = None

    def audio_error(self, message):
        self.page.message.setText(message)
        self.w.notice.setText(message)
        if self.w.library:
            self.w.library.message.setText(message)
        if self.w.rehearsal.session:
            self.w.rehearsal.result.setText(message)

    def appearance(self,p):
        key = tuple(p[k] for k in ("Text scale","Large targets","High contrast","Color safe","Simple view","Reduced motion"))
        if key != self.style:
            self.style = key
            Feedback.style(p)
            self.w.arrange_header()
            for widget in self.w.details:
                widget.setVisible(not p["Simple view"])
            lib = self.w.library
            if lib and (lib.preview.phase is not None) != p["Reduced motion"]:
                lib.preview.phase = .59 if p["Reduced motion"] else None
                for _,clip,_ in lib.cards:
                    clip.phase = lib.preview.phase
                if p["Reduced motion"]:
                    lib.timer.stop()
                    lib.pause.setText("Play animations")
                else:
                    if lib.isVisible():
                        lib.timer.start()
                    lib.pause.setText("Pause animations")
                lib.compact_labels()
                lib.animate()
        if p["Switch scanning"]:
            self.scanner.timer.start(int(p["Scan interval"]))
        else:
            self.scanner.timer.stop()
            self.scanner.choice = False

    def open(self):
        w = self.w
        cfg = w.settings.value()
        name = w.profiles.currentText()
        if (name,cfg) != self.active_profile:
            self.page.load(cfg,name)
            self.active_profile = name,deepcopy(cfg)
            self.examples.clear()
            folder = ROOT/"assets/voice/vosk-model-small-en-us-0.15"
            if folder.is_dir() and not self.page.fields["Voice model"].text():
                self.page.fields["Voice model"].setText(str(folder))
        w.pages.setCurrentWidget(self.page)

    def end(self):
        w = self.w
        if w.runtime and w.runtime.practice:
            w.runtime.practice = False
            w.runtime.configure()
        self.training = None
        self.lens.hide()

    def save(self,config,name):
        w = self.w
        if not name or name=="*":
            raise ValueError("Choose a profile name.")
        if name != w.profiles.currentText() and (name in w.config.apps or name=="Default"):
            raise ValueError("That profile already exists. Select it in Tracking or use another name.")
        w.config.validate(config,{})
        w.settings.load(config)
        w.profiles.setEditText(name)
        w.auto.setChecked(False)
        if not w.apply():
            raise ValueError(w.notice.text())
        self.active_profile = None
        self.open()
        self.appearance(Preferences.load(config))
        self.page.message.setText(f"Saved {name}. Input is paused. Try it in Practice.")

    def request(self, action):
        w,panel = self.w,self.page
        try:
            prefs = panel.value()
            name = panel.name.text().strip()
            cfg = w.settings.value()
            if action == "setup":
                if not name or name=="Default" or name in w.config.apps:
                    base = "Comfort "+prefs["Hands"].lower()
                    name = base
                    suffix = 2
                    while name in w.config.apps:
                        name = f"{base} {suffix}"
                        suffix += 1
                cfg = Preferences.setup(w.config.config,prefs)
                panel.rotation.apply(cfg)
                w.mode.setCurrentText("mouse")
                self.save(cfg,name)
            elif action == "save":
                panel.rotation.apply(cfg)
                cfg["Accessibility"] = prefs
                if prefs["Hands"]!="Both":
                    cfg["Cursor hand"] = prefs["Hands"]
                self.save(cfg,name)
            elif action == "preview":
                self.appearance(prefs)
                panel.message.setText("Feedback is off." if prefs["Feedback"] == "Off" else
                                      "Preview only. Save your profile to keep these settings.")
                self.feedback.announce("Scroll up", prefs)
            elif action == "startup":
                Startup.set_enabled(panel.startup.isChecked(),w.args.engine)
                panel.message.setText("Login preference updated.")
            elif action == "restore":
                w.config.restore()
                w.reload()
                if w.runtime:
                    w.runtime.configure()
                self.active_profile = None
                self.open()
                self.appearance(Preferences.load(w.settings.value()))
                panel.message.setText("Restored the last valid settings backup.")
            elif action == "calibrate":
                w.tabs.setCurrentIndex(0)
                if not w.runtime:
                    w.toggle_camera()
                if w.runtime and not w.calibration:
                    w.start_calibration()
            elif action in ("practice","capture"):
                if w.replay or w.calibration:
                    raise ValueError("Stop replay or finish calibration first.")
                if not w.runtime:
                    w.toggle_camera()
                if not w.runtime:
                    raise ValueError(w.notice.text())
                w.pause()
                w.runtime.practice = action=="practice"
                w.runtime.configure()
                w.enable.setEnabled(False)
                if action=="practice":
                    panel.practice.reset()
                    panel.message.setText("Practice active. Output stays inside the practice field.")
                else:
                    key = panel.train_side.currentText(),panel.train_action.currentText()
                    if getattr(self,"train_key",None)!=key:
                        self.examples.clear()
                    self.train_key = key
                    self.training = monotonic()+1.5, []
                    panel.training.setText("Get ready. Start when the prompt changes.")
            elif action=="end":
                self.end()
                panel.message.setText("Desktop input is paused.")
            elif action=="reset":
                panel.practice.reset()
            elif action=="clear":
                self.training = None
                self.examples.clear()
                panel.training.setText("Ready for example 1 of 3")
            elif action=="rehearse":
                i = panel.learned.currentIndex()
                if i < 0:
                    raise ValueError("Teach a movement first.")
                w.start_practice(cfg, cfg["Trained gestures"][i], i)
            elif action=="forget" and panel.learned.currentIndex()>=0:
                cfg["Trained gestures"].pop(panel.learned.currentIndex())
                self.save(cfg,name)
        except (ValueError,OSError,TypeError,RuntimeError) as error:
            panel.message.setText(str(error))

    def sample(self, hands, now):
        start,samples = self.training
        if now<start:
            return
        panel = self.page
        side,action = self.train_key
        if side not in hands:
            self.training = None
            panel.training.setText(f"Keep your {side.lower()} hand visible. Try again.")
            return
        panel.training.setText(f"Move now · {max(0,1.2-now+start):.1f} s")
        samples.append(PersonalGestures.feature(hands[side]))
        if now-start < 1.2:
            return
        self.training = None
        try:
            if len(samples)<8:
                raise ValueError("Too few frames. Try again.")
            vector = PersonalGestures.vector(samples)
            PersonalGestures.check(vector,self.examples)
            self.examples.append(vector)
            if len(self.examples)==3:
                cfg = self.w.settings.value()
                cfg.setdefault("Trained gestures",[]).append({"Hand":side,"Action":action,"Examples":deepcopy(self.examples)})
                self.examples.clear()
                self.save(cfg,self.w.profiles.currentText())
                panel.training.setText("Movement saved. Verify it in Practice.")
            else:
                panel.training.setText(f"Captured. Ready for example {len(self.examples)+1} of 3.")
        except ValueError as error:
            panel.training.setText(str(error))

    def tick(self,r,now):
        p = r.tracker.pipeline.access
        if self.training:
            self.sample(r.tracker.hands,now)
        if r.practice:
            self.page.practice.accept(r.output)
        if r.safety.message:
            self.w.enable.setText("Enable input")
            self.w.notice.setText(r.safety.message)
        error = r.router.error or r.target.error
        if error and error != self.last_error:
            self.w.notice.setText(error)
            self.page.message.setText(error)
            self.last_error = error
        if r.active or r.practice:
            self.feedback.observe(r.tracker.pipeline, r.output)
        if r.active and p["Magnifier"]:
            if now-self.last_lens>.12:
                self.lens.refresh()
                self.last_lens = now
        else:
            self.lens.hide()

    def disconnect(self, error):
        w = self.w
        retry = w.runtime and w.runtime.tracker.pipeline.access["Reconnect"] and (
            getattr(w.runtime.camera.camera, "stopped", False) or "timed out" in str(error).lower())
        w.stop()
        if retry:
            self.retry = True
            self.next_retry = monotonic()+3
            w.start.setText("Cancel retry")
            w.notice.setText("Camera disconnected. Retrying in preview mode.")
        else:
            w.notice.setText(str(error))

    def close(self):
        self.feedback.close()
        self.scanner.timer.stop()
        self.retry = False
        self.lens.close()
