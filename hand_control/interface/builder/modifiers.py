import sys

from PySide6.QtWidgets import QCheckBox, QGridLayout, QWidget

from ...actions.modifiers import ClickModifiers


class ModifierPicker(QWidget):
    LABELS = ("Shift", "Control", "Option", "Command") if sys.platform == "darwin" else (
        "Shift", "Control", "Alt", "Super")

    def __init__(self, changed):
        super().__init__()
        self.boxes = {}
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for i, (key, label) in enumerate(zip(ClickModifiers.KEYS, self.LABELS)):
            box = QCheckBox(label)
            box.setAccessibleName("Hold " + label + " with click")
            box.toggled.connect(changed)
            self.boxes[key] = box
            layout.addWidget(box, i // 2, i % 2)

    def load(self, keys):
        for key, box in self.boxes.items():
            box.setChecked(key in keys)

    def value(self):
        return [key for key, box in self.boxes.items() if box.isChecked()]

    @classmethod
    def label(cls, action, keys):
        names = [label for key, label in zip(ClickModifiers.KEYS, cls.LABELS) if key in keys]
        return " + ".join([*names, action])
