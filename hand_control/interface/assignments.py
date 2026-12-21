from ..gestures.finger_sets import FingerSets
from PySide6.QtWidgets import QFormLayout, QLabel, QVBoxLayout, QWidget

from .controls.choices import VisualChoice
from ..actions.shortcuts import Shortcuts
from ..modes import MODES


class Assignments(QWidget):
    """Edit the six discrete swipe actions for each non-pointer mode."""

    def __init__(self):
        super().__init__()
        page = QVBoxLayout(self)
        page.setContentsMargins(16, 18, 16, 18)
        self.header = QLabel()
        self.header.setObjectName("heading")
        page.addWidget(self.header)
        legend = QLabel("Swipe with the cursor hand. Mouse output is suspended in this mode.")
        legend.setWordWrap(True)
        legend.setObjectName("muted")
        page.addWidget(legend)
        self.forms = {}
        self.boxes = {}
        for name, cls in MODES.items():
            if not hasattr(cls, "shortcuts"):
                continue
            body = QWidget()
            form = QFormLayout(body)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            self.forms[name] = body
            self.boxes[name] = {}
            for gesture, command in cls.shortcuts.items():
                box = VisualChoice()
                box.setAccessibleName(FingerSets.swipe_label(gesture))
                for key in (*Shortcuts.COMMANDS, "Disabled"):
                    box.addItem(key.capitalize(), key)
                box.setCurrentIndex(box.findData(command))
                self.boxes[name][gesture] = box
                form.addRow(FingerSets.swipe_label(gesture), box)
            page.addWidget(body)
        page.addStretch()

    def select(self, mode):
        self.header.setText(mode.capitalize()+" controls")
        for name, body in self.forms.items():
            body.setVisible(name == mode)

    def load(self, settings):
        for mode, group in self.boxes.items():
            values = settings.get("Mode shortcuts", {}).get(mode, {})
            for gesture, box in group.items():
                box.setCurrentIndex(box.findData(values.get(gesture, MODES[mode].shortcuts[gesture])))

    def save(self, settings):
        commands = {}
        for mode, boxes in self.boxes.items():
            changes = {key: box.currentData() for key, box in boxes.items()
                       if box.currentData() != MODES[mode].shortcuts[key]}
            if changes:
                commands[mode] = changes
        if commands:
            settings["Mode shortcuts"] = commands
        else:
            settings.pop("Mode shortcuts", None)
