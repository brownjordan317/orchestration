from PySide6.QtCore import Signal, QSignalBlocker
from PySide6.QtWidgets import QWidget, QGridLayout, QLabel, QTabBar, QCheckBox, QPushButton, QButtonGroup

from ...actions.modifiers import ClickModifiers
from ...gestures.finger_modifiers import FingerModifiers
from ...gestures.modifier_families import ModifierFamilies
from ...gestures.pinch import Pinch
from .modifiers import ModifierPicker
from .modifier_demo import ModifierDemo
from ..controls.art import Art
from ..controls.choices import VisualChoice


class FingerModifierPanel(QWidget):
    changed = Signal(dict)
    learn = Signal(str)

    def __init__(self, config):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        self.method = QTabBar()
        self.method.setUsesScrollButtons(True)
        self.method.setAccessibleName("Modifier gesture")
        self.method.addTab(Art.icon("Both"), "Two hands")
        self.method.addTab(Art.icon("Index pinch","Left"), "Extra left fingertip")
        grid.addWidget(self.method, 0, 0, 1, 4)
        self.preset = QPushButton("Use Shift + Ctrl")
        self.preset.clicked.connect(self.suggest)
        Art.decorate(self.preset,"keys","Assign Shift to right ring and Control to right pinky.")
        grid.addWidget(self.preset, 7, 0, 1, 4)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        grid.addWidget(self.hint, 1, 0, 1, 4)
        self.boxes, self.right = {}, {}
        self.groups = [[], []]
        self.fingers = [QButtonGroup(self), QButtonGroup(self)]
        for group, boxes in enumerate((self.right, self.boxes)):
            for i, finger in enumerate(Pinch.TIPS):
                row, col = 2 + i, 0
                box = VisualChoice()
                box.addItem("Off", "")
                for label, key in zip(ModifierPicker.LABELS, ClickModifiers.KEYS):
                    box.addItem(label, key)
                box.setAccessibleName(("Left extra " if group else "Right ") + finger + " modifier")
                label = QPushButton(finger.capitalize()+" pinch")
                label.setCheckable(True)
                self.fingers[group].addButton(label,i)
                label.setAccessibleName("Preview " + ("left " if group else "right ") + finger + " pinch")
                label.setMinimumHeight(48)
                Art.decorate(label, finger.capitalize()+" pinch", "Preview this finger in the diagram.", 40)
                label.setIcon(Art.icon(finger.capitalize()+" pinch","Left" if group else "Right"))
                label.clicked.connect(lambda checked=False, name=finger:self.preview(name))
                grid.addWidget(label, row, col, 1, 2)
                grid.addWidget(box, row, col + 2, 1, 2)
                boxes[finger] = box
                self.groups[group].extend((label, box))
                box.currentIndexChanged.connect(self.update_mapping)
        self.sticky = QCheckBox("Sticky modifier · next click only")
        self.sticky.setToolTip("Tap and release a right pinch. Click within five seconds, or repeat the pinch to cancel.")
        self.sticky.setAccessibleDescription(self.sticky.toolTip())
        self.sticky.toggled.connect(self.update_mapping)
        grid.addWidget(self.sticky, 6, 0, 1, 4)
        self.key = VisualChoice()
        self.key.setAccessibleName("Modifier to learn")
        for label, key in zip(ModifierPicker.LABELS, ClickModifiers.KEYS):
            self.key.addItem(label, key)
        self.try_pair = QPushButton("Learn a comfortable pair")
        Art.decorate(self.try_pair,"learn","Try a pair in camera preview. Desktop input stays paused.")
        self.try_pair.clicked.connect(lambda: self.learn.emit(self.key.currentData()))
        grid.addWidget(self.key, 8, 0, 1, 2)
        grid.addWidget(self.try_pair, 8, 2, 1, 2)
        self.groups[0].extend((self.preset, self.sticky, self.key, self.try_pair))
        grid.setVerticalSpacing(12)
        grid.setRowStretch(9,1)
        self.demo = ModifierDemo(self)
        self.method.currentChanged.connect(self.show_method)
        self.show_method(0)
        self.load(config)

    def show_method(self, index):
        for i, widgets in enumerate(self.groups):
            for widget in widgets:
                widget.setVisible(i == index)
        self.hint.setText("Pinch on the right to steer, then click with the left. Keep the right pinch while switching buttons."
                          if index == 0 else "Touch your left thumb with the click finger and a modifier finger together. Keep the click finger touching to drag.")

        if hasattr(self.demo, "clicks"):
            self.demo.load(self.demo.config)

    def preview(self, name):
        self.demo.finger = name
        self.demo.refresh()

    def animate(self, phase):
        if self.demo.isVisible():
            self.demo.clip.phase = phase
            self.demo.clip.update()

    def load(self, config):
        access = config.get("Accessibility", {})
        ignored = access.get("Ignored fingers", [])
        both = access.get("Hands", "Both") == "Both" and access.get("Contact") not in ("No pinch", "Index to middle")
        for boxes, field in ((self.right, ModifierFamilies.FIELD), (self.boxes, FingerModifiers.FIELD)):
            for name, box in boxes.items():
                with QSignalBlocker(box):
                    box.setCurrentIndex(box.findData(config.get(field, {}).get(name, "")))
                    box.setEnabled(name.capitalize() not in ignored and (both if boxes is self.right else
                                   access.get("Contact", "Thumb to tip") == "Thumb to tip"))
        self.preset.setEnabled(both and all(self.right[f].isEnabled() for f in ModifierFamilies.PRESET))
        self.try_pair.setEnabled(both)
        with QSignalBlocker(self.sticky):
            self.sticky.setChecked(config.get(ModifierFamilies.STICKY, False))

        self.demo.load(config)
        for box in (*self.boxes.values(), *self.right.values()):
            box.describe(box.currentText())

    def suggest(self):
        self.changed.emit({ModifierFamilies.FIELD: self.values(self.right) | ModifierFamilies.PRESET})

    @staticmethod
    def values(boxes):
        return {name: box.currentData() for name, box in boxes.items() if box.currentData()}

    def update_mapping(self):
        boxes = self.right if self.method.currentIndex() == 0 else self.boxes
        for name, box in boxes.items():
            if self.sender() is box:
                self.demo.finger = name
        self.changed.emit({FingerModifiers.FIELD: self.values(self.boxes),
                           ModifierFamilies.FIELD: self.values(self.right),
                           ModifierFamilies.STICKY: self.sticky.isChecked()})
