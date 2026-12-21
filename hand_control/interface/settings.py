from copy import deepcopy
import sys

from PySide6.QtCore import Qt
from ..gestures.finger_sets import FingerSets
from PySide6.QtWidgets import (QWidget, QFormLayout, QSlider, QLabel,
                               QHBoxLayout, QScrollArea, QTabWidget)
from ..gestures.pointer_poses import PointerPoses
from ..gestures.comfort import Comfort
from ..modes.mouse.bindings import Bindings
from .controls.art import Art
from .controls.choices import VisualChoice
from .assignments import Assignments


class Settings(QTabWidget):
    RANGES = {
        "Slow movement multiplier": (.1, 2, .01), "Fast movement multiplier": (.5, 5, .01),
        "Smoothing milliseconds": (0, 100, 1), "Prediction milliseconds": (0, 40, 1),
        "Minimum hand confidence": (.5, .99, .01), "Swipe distance in palm lengths": (.1, 3, .01),
        "Finger extension threshold": (.01, .5, .005), "Finger hysteresis": (0, .3, .005),
        "Occlusion grace milliseconds": (0, 1000, 10), "Pinch contact": (.1, .5, .01),
        "Pinch release": (.2, .9, .01)
    }

    GUIDES = {
        "Slow movement multiplier": ("Precision", "Lower this for smaller pointer steps when moving slowly."),
        "Fast movement multiplier": ("Fast movement", "Higher values cover more screen distance with a quick movement."),
        "Smoothing milliseconds": ("Smoothing (ms)", "Higher values reduce jitter but can add delay."),
        "Prediction milliseconds": ("Prediction (ms)", "Anticipate movement to reduce lag. Reduce if the pointer overshoots."),
        "Minimum hand confidence": ("Tracking confidence", "Raise this to reject uncertain hands."),
        "Swipe distance in palm lengths": ("Swipe length (palms)", "Increase to avoid accidental swipes."),
        "Finger extension threshold": ("Finger reach", "Lower this to recognize more relaxed fingers."),
        "Finger hysteresis": ("Pose stability", "Keep a finger active through small bends."),
        "Occlusion grace milliseconds": ("Tracking grace (ms)", "Keep a gesture through a brief obstruction."),
        "Pinch contact": ("Pinch distance", "Raise this to accept a wider fingertip gap."),
        "Pinch release": ("Release distance", "Separate the fingers this far to end a pinch."),
    }

    def __init__(self):
        super().__init__()
        self.setMinimumWidth(405)
        self.sliders, self.actions = {}, {}
        self.page("Sensitivity")
        for name, (low, high, step) in self.RANGES.items():
            if name in ("Slow movement multiplier", "Minimum hand confidence", "Pinch contact"):
                self.heading({"Slow movement multiplier":"Pointer", "Minimum hand confidence":"Recognition",
                              "Pinch contact":"Pinching"}[name])
            row = QHBoxLayout()
            slider = QSlider(Qt.Horizontal)
            title, help_text = self.GUIDES[name]
            slider.setAccessibleName(title)
            slider.setAccessibleDescription(help_text)
            slider.setToolTip(help_text)
            slider.setRange(round(low/step), round(high/step))
            label = QLabel()
            label.setFixedWidth(46)
            label.setAlignment(Qt.AlignRight)
            slider.valueChanged.connect(lambda v, l=label, s=step: l.setText(f"{v*s:.3g}"))
            self.sliders[name] = (slider, step, label)
            row.addWidget(slider)
            row.addWidget(label)
            caption = QLabel(title)
            caption.setToolTip(help_text)
            caption.setBuddy(slider)
            self.layout_form.addRow(caption, row)
        self.page("Bindings")
        self.side = self.combo("Cursor hand", ("Right", "Left"))
        self.pointer = {name: self.combo(name, PointerPoses.OPTIONS) for name in PointerPoses.DEFAULTS}
        self.heading("Left-hand pinches")
        for finger in Bindings.FINGERS:
            name = "Thumb to "+finger
            self.actions["Left hand", name] = self.combo(name, (*Bindings.ACTIONS, "Media wheel") if finger == "pinky" else Bindings.ACTIONS)
        self.right_heading = self.heading("Right-hand contacts")
        for finger in Bindings.FINGERS:
            name = "Thumb to "+finger
            self.actions["Right hand", name] = self.combo(name, Bindings.ACTIONS)
        name = "Left thumb to index + Right thumb to index"
        self.actions["Both hands", name] = self.combo("Both index pinches", ("Scroll", "Disabled", *list(Bindings.ACTIONS)[:3]))
        name = "Left thumb to middle + Right thumb to middle"
        self.actions["Both hands", name] = self.combo("Both middle pinches", ("Zoom and rotate", "Disabled", *list(Bindings.ACTIONS)[:3]))
        self.heading("Trackpad swipes")
        for name in Bindings.SWIPES:
            group = "Mac swipes" if sys.platform == "darwin" and name.startswith("3") else "Swipes"
            options = [k for k, v in Bindings.COMMANDS.items() if "mac" not in v or sys.platform == "darwin"]
            self.actions[group, name] = self.combo(FingerSets.swipe_label(name), options)

        self.commands = Assignments()
        self.addTab(self.commands, Art.icon("Commands"), "Commands")
        self.select_mode("mouse")

    def select_mode(self, mode):
        self.setTabVisible(1, mode == "mouse")
        self.setTabVisible(2, mode != "mouse")
        self.commands.select(mode)
        self.setCurrentIndex(1 if mode == "mouse" else 2)

    def page(self, name):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        self.layout_form = QFormLayout(body)
        self.layout_form.setContentsMargins(16, 18, 16, 18)
        self.layout_form.setVerticalSpacing(16)
        self.layout_form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.layout_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.layout_form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        scroll.setWidget(body)
        self.addTab(scroll, Art.icon(name), name)

    def heading(self, title):
        label = QLabel(title)
        label.setObjectName("heading")
        self.layout_form.addRow(label)
        return label

    def combo(self, title, options):
        box = VisualChoice()
        box.setAccessibleName(title)
        box.addItems(list(options))
        self.layout_form.addRow(title, box)
        return box

    def load(self, config):
        self.original = deepcopy(config)
        self.commands.load(config)
        side, _, _, _ = Bindings.load(config)
        c = Comfort.load(config.get("Comfort",{}))
        show_right = "Right hand" in config or config.get("Accessibility",{}).get("Hands")=="Right"
        self.layout_form.setRowVisible(self.right_heading, show_right)
        for (group,name),box in self.actions.items():
            if group=="Right hand":
                self.layout_form.setRowVisible(box,show_right)
        self.side.setCurrentText(side)
        for name, box in self.pointer.items():
            box.setCurrentText(config.get("Pointer poses", {}).get(name, PointerPoses.DEFAULTS[name]))
        defaults = (c.precision, c.speed, c.smoothing_ms, c.prediction_ms, c.confidence, c.swipe,
                    c.extension, c.hysteresis, c.grace_ms, c.contact, c.release)
        for (slider, step, label), value in zip(self.sliders.values(), defaults):
            slider.setValue(round(value/step))
            label.setText(f"{value:.3g}")
        for (group, name), combo in self.actions.items():
            fallback = config.get("Either hand", {}).get(name, "Disabled")
            if group.endswith("wipes"):
                fallback = config.get("Swipes", {}).get(name, Bindings.SWIPES[name])
            combo.setCurrentText(config.get(group, {}).get(name, fallback))

    def value(self):
        result = deepcopy(self.original)
        result["Cursor hand"] = self.side.currentText()
        poses = {name: box.currentText() for name, box in self.pointer.items()}
        if poses != PointerPoses.DEFAULTS or "Pointer poses" in result:
            result["Pointer poses"] = poses
        result["Comfort"] = {k: round(s.value()*step, 4) for k, (s, step, _) in self.sliders.items()}
        for (group, name), combo in self.actions.items():
            if group=="Right hand" and combo.currentText()=="Disabled" and name not in result.get(group,{}):
                continue
            result.setdefault(group, {})[name] = combo.currentText()
        self.commands.save(result)
        Bindings.load(result)
        return result
