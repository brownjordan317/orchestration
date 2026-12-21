"""Offscreen dashboard test with a supplied photo. Never starts the webcam."""
import argparse
import json
import tempfile
from pathlib import Path
from time import monotonic, sleep
from threading import Event
from PySide6.QtCore import QTimer, Qt
from PySide6.QtTest import QTest
from hand_control.tracking.engines.base import Tracker
from unittest.mock import Mock, patch

import cv2
from PySide6.QtWidgets import QApplication
from hand_control.interface.dashboard import Dashboard
from hand_control.gestures.finger_sets import FingerSets
from hand_control.interface.theme import Theme
from hand_control.paths import BINDINGS
from hand_control.core.configuration import Configuration
from hand_control.core.recording import Replay


class SampleCamera:
    stopped = False

    def __init__(self, index):
        self.latest = self.image

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self):
        self.captured = monotonic()
        return self.image.copy()


class StalledTracker(Tracker):
    def detect(self, frame):
        self.entered.set()
        self.release.wait(5)
        return []

    def __exit__(self, *exc):
        pass


class DashboardTest:
    @staticmethod
    def check_stall(w, app, engine):
        StalledTracker.entered, StalledTracker.release = Event(), Event()
        with patch.dict("hand_control.core.runtime.ENGINES", {engine: StalledTracker}):
            w.start.click()
            worker = w.runtime.camera.worker
            try:
                assert StalledTracker.entered.wait(1)
                start = monotonic()
                QTimer.singleShot(0, lambda: w.tabs.setCurrentIndex(1))
                w.tick()
                app.processEvents()
                assert w.pages.currentWidget() is w.library
                w.start.click()
                assert w.runtime is None and worker.is_alive()
                assert monotonic() - start < 1, "Blocked detector stalled the dashboard"
                w.tabs.setCurrentIndex(0)
            finally:
                StalledTracker.release.set()
                worker.join(1)
            assert not worker.is_alive()
            print("Dashboard stayed responsive during a stalled detector")

    @staticmethod
    def run():
        parser = argparse.ArgumentParser()
        parser.add_argument("photo")
        parser.add_argument("--engine", default="native")
        parser.add_argument("--screenshot")
        args = parser.parse_args()
        SampleCamera.image = cv2.imread(args.photo)
        assert SampleCamera.image is not None
        args.camera, args.gain, args.mode, args.profile = 0, None, None, ""
        args.overlay = args.enable = args.record = False
        args.backend = "pynput"
        app = QApplication([])
        app.setStyle("Fusion")
        app.setStyleSheet(Theme.STYLE)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            fixture = json.loads(BINDINGS.read_text())
            fixture.setdefault("Pointer poses", {})["Reposition"] = "Open palm"
            (root/"bindings.json").write_text(json.dumps(fixture))
            (root/"profiles.json").write_text("{}")
            cfg = Configuration(bindings=root/"bindings.json", profiles=root/"profiles.json")
            with patch("hand_control.interface.dashboard.Configuration", return_value=cfg), \
                 patch("hand_control.core.runtime.Camera", SampleCamera), \
                 patch("hand_control.core.recording.RECORDINGS", root):
                w = Dashboard(args)
                w.timer.stop()
                def next_frame():
                    previous = w.last_frame
                    deadline = monotonic() + 20
                    while w.last_frame == previous:
                        w.tick()
                        app.processEvents()
                        assert w.runtime and monotonic() < deadline, w.notice.text()
                        sleep(.002)

                feedback = w.access.feedback
                feedback.tone.play = Mock()
                feedback.speech.play = Mock()
                w.show()
                app.processEvents()
                assert w.settings.value() == cfg.config
                DashboardTest.check_stall(w, app, args.engine)
                w.tabs.setCurrentIndex(1)
                library = w.library
                assert library.window() is w and w.pages.currentWidget() is library
                app.processEvents()
                assert library.cards[0][0].height() >= 180
                assert not library.grab().isNull()
                assert library.practices[0].height() < library.cards[0][0].height() / 2
                chooser = library.boxes["Left"].base
                chooser.setFocus()
                QTest.keyClick(chooser, Qt.Key_Space)
                app.processEvents()
                menu = chooser.menu
                assert menu.isVisible() and all(not t.icon().isNull() for t in menu.tiles)
                assert all(t.accessibleName() and t.accessibleDescription() for t in menu.tiles)
                QTest.keyClick(menu.tiles[0], Qt.Key_Right)
                assert menu.tiles[1].hasFocus()
                QTest.keyClick(menu.tiles[1], Qt.Key_Return)
                assert chooser.currentIndex() == 1 and chooser.menu is None
                chooser.showPopup()
                app.processEvents()
                QTest.keyClick(chooser.menu.tiles[1], Qt.Key_Escape)
                assert chooser.currentIndex() == 1 and chooser.menu is None
                original_size = w.size()
                w.resize(600,710)
                app.processEvents()
                assert library.split.compact and library.split.tabs.isVisible()
                library.cards[0][0].click()
                assert library.editor.isVisible() and not library.scroll.isVisible()
                w.resize(original_size)
                app.processEvents()
                assert library.scroll.isVisible() and library.editor.isVisible()
                library.discard()
                middle = next(i for i, item in enumerate(library.entries) if item["Action"] == "Middle click")
                library.select(middle)
                assert library.modifiers.isVisible()
                for key in ("shift", "ctrl"):
                    library.modifiers.boxes[key].click()
                assert library.store(), library.hint.text()
                assert library.settings.value()["Click modifiers"]["Left.ring"] == ["shift", "ctrl"]
                assert library.settings.value()["Left hand"] == cfg.config["Left hand"]
                library.select(middle)
                assert library.modifiers.value() == ["shift", "ctrl"]
                library.delete_card(middle)
                assert "Click modifiers" not in library.settings.value()
                library.undo_delete()
                assert library.modifiers.value() == ["shift", "ctrl"]
                library.discard()
                scroll_index = next(i for i, item in enumerate(library.entries) if item["Action"] == "Scroll up")
                library.select(scroll_index)
                library.chime.setCurrentText("Rise")
                library.listen.click()
                assert Path(feedback.tone.play.call_args.args[0]).name == "Rise.wav"
                assert library.store()
                assert library.settings.value()["Gesture chimes"] == {"mouse|Scroll up":"Rise"}
                assert library.settings.value()["Both hands"] == cfg.config["Both hands"]
                assert library.chime.currentText() == "Rise"
                library.discard()
                library.toggle()
                assert library.preview.phase is not None and not library.timer.isActive()
                library.toggle()
                assert library.preview.phase is None and library.timer.isActive()
                library.cards[0][0].click()
                library.boxes["Right"].base.setCurrentText("Open palm")
                assert not library.save.isEnabled() and not library.commit.isEnabled()
                assert "same pose" in library.hint.text()
                library.boxes["Right"].base.setCurrentText("Middle")
                assert library.store()
                assert library.settings.value()["Pointer poses"]["Move pointer"] == "Middle only"
                for name in ("Reposition", "Move pointer"):
                    index = next(i for i, entry in enumerate(library.entries) if entry["Action"] == name)
                    library.crosses[index].click()
                    assert not any(r["Action"] == name for r in library.entries)
                    assert library.settings.value()["Pointer poses"][name] == "Disabled"
                library.discard()
                for i, entry in enumerate(library.entries):
                    library.cards[i][0].click()
                    assert all(box.isVisible() for box in library.boxes.values())
                    assert library.draft()["Action"] == entry["Action"], entry
                library.cards[0][0].click()
                assert library.boxes["Left"].base.currentText() == "Not used"
                library.boxes["Left"].base.setCurrentText("Open palm")
                assert library.store(), library.hint.text()
                assert library.rules[0]["Left"] == "Open palm"
                assert library.rules[0]["Action"] == "Move pointer"
                assert library.settings.value()["Pointer poses"]["Move pointer"] == "Disabled"
                library.discard()
                library.new()
                for picker in (library.boxes["Left"], library.boxes["Right"], library.advanced.fields["First pose"]):
                    for pose in FingerSets.TIPS:
                        picker.load(pose)
                        assert picker.currentData() == pose
                library.new()
                for side, first, extras, expected in (
                    ("Left", "Thumb", (16,), "Thumb + Ring"),
                    ("Right", "Index", (20, 16), "Index + Ring + Pinky"),
                ):
                    picker = library.boxes[side]
                    assert picker.base.count() <= 11
                    picker.base.setCurrentText(first)
                    picker.add.click()
                    for tip in extras:
                        assert picker.buttons[tip].isVisible()
                        picker.buttons[tip].click()
                    assert library.draft()[side] == expected
                assert library.store(), library.hint.text()
                assert library.rules[0]["Right"] == "Index + Ring + Pinky"
                library.cards[0][0].click()
                assert library.boxes["Left"].currentData() == "Thumb + Ring"
                right = library.boxes["Right"]
                right.buttons[16].click()
                assert library.draft()["Right"] == "Index + Pinky"
                right.base.setCurrentText("Middle")
                assert library.draft()["Right"] == "Middle + Pinky"
                right.base.setCurrentText("Open palm")
                assert library.draft()["Right"] == "Open palm"
                library.discard()
                for side, other in (("Left", "Right"), ("Right", "Left")):
                    library.new()
                    picker = library.boxes[side]
                    assert picker.add.isVisible()
                    picker.add.click()
                    picker.buttons[8].click()
                    picker.buttons[20].click()
                    assert picker.buttons[8].isChecked() and picker.buttons[20].isChecked()
                    picker.only.click()
                    library.boxes["Action"].setCurrentText("Mute")
                    assert library.draft()[side] == "Index + Pinky" and library.draft()[other] == ""
                    assert library.store(), library.hint.text()
                    assert library.draft()[side] == "Index + Pinky"
                    library.discard()
                library.discard()
                library.search.setText("zoom")
                assert sum(card.isVisible() for card, _, _ in library.cards) == 2
                library.search.clear()
                library.new()
                library.boxes["Left"].base.setCurrentText("Middle pinch")
                library.boxes["Right"].base.setCurrentText("Middle pinch")
                assert not library.save.isEnabled()
                library.finger_toggle.click()
                assert library.finger_panel.isVisible()
                panel = library.finger_panel
                panel.right["index"].setCurrentText("Shift")
                assert "Scroll" in library.message.text()
                assert panel.right["index"].currentText() == "Off"
                panel.preset.click()
                panel.sticky.click()
                assert panel.demo.isVisible() and not library.editor.isVisible()
                assert library.save.isEnabled()
                assert panel.demo.steps[2][1].text() == "Shift + Left click"
                panel.demo.buttons[2].click()
                assert panel.demo.steps[2][1].text() == "Shift + Middle click"
                library.toggle()
                assert panel.demo.clip.phase is not None
                library.toggle()
                assert library.settings.value()["Right pinch modifiers"] == {"ring":"shift","pinky":"ctrl"}
                assert library.settings.value()["Sticky modifiers"]
                panel.try_pair.click()
                assert w.rehearsal.fitting and w.runtime.practice
                next_frame()
                app.processEvents()
                w.rehearsal.back.click()
                assert w.pages.currentWidget() is library
                panel.method.setCurrentIndex(1)
                pinky = library.finger_panel.boxes["pinky"]
                pinky.setCurrentText("Control")
                assert library.settings.value()["Finger modifiers"]["pinky"] == "ctrl"
                library.discard()
                assert pinky.currentData() == library.baseline.get("Finger modifiers", {}).get("pinky", "")
                library.finger_toggle.click()
                middle = next(i for i, r in enumerate(library.entries) if r["Action"] == "Middle click")
                library.select(middle)
                assert library.add_pair.isVisible()
                library.add_pair.click()
                for button in ("Middle click", "Left click"):
                    if button == "Left click":
                        library.select(next(i for i, r in enumerate(library.entries) if r["Action"] == button))
                        library.add_pair.click()
                    assert library.draft()["Right"] == "Ring pinch"
                    assert library.draft()["Action"] == button and library.selected_keys() == ["shift"]
                    assert library.store(), library.hint.text()
                assert len(library.settings.value()["Click modifiers"]) == 2
                for index in (0, 1):
                    library.select(index)
                    assert library.selected_keys() == ["shift"]
                library.discard()
                library.new()
                assert library.draft()["Action"] == "Hold Control" and library.draft()["Motion"] == "No movement"
                assert library.store()
                assert any(r["Action"] == "Middle click" for r in library.entries)
                library.new()
                assert library.draft()["Left"] != "Ring pinch"
                library.boxes["Left"].base.setCurrentText("Ring pinch")
                library.boxes["Right"].base.setCurrentText("Index pinch")
                picker = library.boxes["Action"]
                assert picker.category.currentText() == "Hold a key"
                picker.category.setCurrentText("Mouse")
                picker.action.setCurrentText("Left click")
                assert library.modifiers.isVisible()
                picker.category.setCurrentText("Media")
                assert not library.modifiers.isVisible()
                picker.action.setCurrentText("Mute")
                assert library.draft()["Action"] == "Mute"
                library.threshold.setValue(1.5)
                assert not library.save.isEnabled() and not library.commit.isEnabled()
                library.cards[0][0].click()
                library.boxes["Action"].setCurrentText("Mute")
                library.options.click()
                library.chime.setCurrentText("Double tap")
                library.advanced.fields["Repeat ms"].setValue(600)
                library.advanced.fields["Activation"].setCurrentText("Repeat")
                assert library.store()
                assert library.rules[0]["Repeat ms"] == 600
                assert library.chime.currentText() == "Double tap"
                library.practices[0].click()
                assert w.runtime and w.runtime.practice and not w.runtime.active, library.message.text()
                assert w.rehearsal.session.recipe == library.rules[0]
                next_frame()
                app.processEvents()
                assert w.rehearsal.mirror.hands and w.runtime.pointer is None, w.notice.text()
                with patch.object(w.rehearsal.session, "matches", return_value=True):
                    w.rehearsal.session.pipeline.access["Feedback"] = "Tone and speech"
                    feedback.speech.play.reset_mock()
                    next_frame()
                    next_frame()
                    feedback.speech.play.assert_called_once_with("Mute")
                    assert Path(feedback.tone.play.call_args.args[0]).name == "Double tap.wav"
                w.rehearsal.retry.click()
                assert not w.rehearsal.session.success
                w.rehearsal.back.click()
                assert w.runtime is None and w.pages.currentWidget() is library
                assert "Gestures" not in cfg.config
                assert library.rules[0]["Action"] == "Mute"
                assert library.crosses[0].text() == "×"
                library.crosses[library.editing].click()
                assert not library.rules and library.undo.isVisible()
                w.tabs.setCurrentIndex(0)
                assert not library.timer.isActive()
                w.tabs.setCurrentIndex(1)
                assert w.library is library and library.timer.isActive()
                library.undo.click()
                assert library.rules[0]["Action"] == "Mute"
                library.crosses[library.editing].click()
                index = next(i for i, r in enumerate(library.entries) if r["Action"] == "Scroll up")
                assert "Scroll down" in library.crosses[index].toolTip()
                library.crosses[index].click()
                assert not any(r["Action"].startswith("Scroll") for r in library.entries)
                library.undo.click()
                assert library.entries[library.editing]["Action"] == "Scroll up"
                library.new()
                library.finish()
                w.tabs.setCurrentIndex(0)
                w.reload()
                assert w.settings.value()["Gestures"][0]["Motion"] == "No movement"
                w.toggle_camera()
                assert w.runtime, w.notice.text()
                w.toggle_record()
                path = w.runtime.recorder.path
                for _ in range(25):
                    next_frame()
                    app.processEvents()
                assert w.runtime and not w.runtime.active, w.notice.text()
                assert len(w.runtime.tracker.hands) == 2
                if args.screenshot:
                    w.grab().save(args.screenshot)
                w.toggle_record()
                rows = list(Replay(path).frames())
                assert len(rows) == 25
                assert all(row["event"] == event for row, _, event, _ in rows)
                w.ring.setChecked(True)
                w.overlay.refresh(w.runtime.tracker.pipeline)
                app.processEvents()
                assert w.overlay.isVisible()
                from hand_control.gestures.radial import RadialMenu
                mode = w.runtime.tracker.pipeline.mode
                mode.wheel = RadialMenu()
                mode.wheel.selection = w.screen.wheel = "right"
                w.overlay.refresh(w.runtime.tracker.pipeline)
                assert w.overlay.width() == 270
                assert not w.overlay.grab().isNull() and not w.screen.grab().isNull()
                mode.wheel = w.screen.wheel = None
                w.overlay.hide()
                w.start_calibration()
                assert not w.runtime.active
                from tests.unit.test_pipeline import PipelineTests
                for side, finger, x in (("Left", None, 300), ("Left", "index", 300),
                                        ("Right", None, 300), ("Right", None, 100), ("Right", None, 540)):
                    w.start_calibration()
                    w.sample_start = 0
                    for _ in range(24):
                        w.sample({side: PipelineTests.detection(side, x, finger=finger)["points"]})
                assert w.calibration is None and w.gain.value() != 3
                w.new_profile()
                w.profiles.setEditText("Test")
                w.mode.setCurrentText("presentation")
                box = w.settings.commands.boxes["presentation"]["2 fingers right"]
                box.setCurrentIndex(box.findData("last slide"))
                w.apply()
                next_frame()
                assert w.runtime.tracker.pipeline.name == "presentation", w.notice.text()
                assert w.runtime.tracker.pipeline.mode.pad.actions["2 fingers right"] == {"shortcut":"last slide"}
                w.tabs.setCurrentIndex(2)
                access = w.access.page
                access.choice_rows["Hands"].group.button(1).click()
                assert access.value()["Hands"] == "Left"
                access.choice_rows["Hands"].group.button(0).click()
                w.resize(600,710)
                app.processEvents()
                assert access.sections.isVisible() and not access.menu.isVisible()
                access.sections.setCurrentIndex(1)
                assert access.pages.currentIndex() == 1
                w.resize(original_size)
                app.processEvents()
                access.menu.setCurrentRow(7)
                rotation = access.rotation
                rotation.add("org.example.viewer")
                rotation.rows[-1].preset.setCurrentText("Apple Maps")
                assert rotation.rows[-1].left.text() == "Alt+Left"
                rotation.rows[-1].right.setText("Shift+R")
                access.fields["Feedback"].setCurrentText("Tone and speech")
                access.fields["Chime"].setCurrentText("Pop")
                w.access.request("preview")
                feedback.speech.play.assert_called_with("Scroll up")
                assert Path(feedback.tone.play.call_args.args[0]).name == "Pop.wav"
                access.fields["Hands"].setCurrentText("Right")
                access.fields["Contact"].setCurrentText("No pinch")
                access.fields["Tremor"].setChecked(True)
                access.fields["Reduced motion"].setChecked(True)
                access.fields["High contrast"].setChecked(True)
                access.fields["Large targets"].setChecked(True)
                access.fields["Text scale"].setValue(125)
                w.access.request("setup")
                assert cfg.profile == "Comfort right", access.message.text()
                reopened = Configuration(bindings=root/"bindings.json", profiles=root/"profiles.json")
                assert reopened.profile == "Comfort right"
                assert reopened.effective["App rotation"]["org.example.viewer"] == ["Alt+Left", "Shift+R"]
                rotation.remove(rotation.rows[-1])
                w.access.request("save")
                assert "org.example.viewer" not in cfg.effective["App rotation"]
                assert len(w.runtime.tracker.pipeline.mode.custom.rules)>0
                access.menu.setCurrentRow(5)
                w.access.request("practice")
                assert w.runtime.practice and not w.runtime.active and w.runtime.pointer is None
                w.runtime.router.keys.events.put("Scroll down")
                next_frame()
                assert access.practice.scroll == -1
                feedback.speech.play.assert_called_with("Scroll down")
                assert Path(feedback.tone.play.call_args.args[0]).name == "Pop.wav"
                w.tabs.setCurrentIndex(1)
                app.processEvents()
                assert not w.library.timer.isActive() and not w.runtime.practice
                w.tabs.setCurrentIndex(2)
                access.menu.setCurrentRow(6)
                access.train_action.setCurrentText("Mute")
                for _ in range(3):
                    w.access.request("capture")
                    start = w.access.training[0]
                    for i in range(13):
                        w.access.sample({"Right":PipelineTests.detection(x=150+i*12)["points"]}, start+i*.101)
                assert len(cfg.effective.get("Trained gestures",[]))==1,access.training.text()
                w.access.request("rehearse")
                next_frame()
                assert w.rehearsal.session.learned == 0 and w.runtime.practice
                w.rehearsal.back.click()
                assert w.runtime and not w.runtime.practice and not w.runtime.active
                w.access.request("forget")
                assert not cfg.effective["Trained gestures"]
                w.tabs.setCurrentIndex(0)
                w.stop()
                with patch("hand_control.interface.dashboard.QFileDialog.getOpenFileName", return_value=(str(path), "")):
                    w.toggle_replay()
                    w.tick()
                    assert w.replay and not w.runtime
                w.close()
                print("Dashboard, two-hand detection, profile switching, recording and replay passed")


if __name__ == "__main__":
    DashboardTest.run()
