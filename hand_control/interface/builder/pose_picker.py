from PySide6.QtCore import Signal
from PySide6.QtWidgets import QGridLayout, QPushButton, QWidget

from ..controls.choices import VisualChoice
from ..controls.art import Art
from ...gestures.combinations import Combinations
from ...gestures.finger_sets import FingerSets


class PosePicker(QWidget):
    """Compose an exact pose while keeping the saved gesture IDs stable."""

    changed = Signal()
    solo = Signal(str)

    def __init__(self, side, access):
        super().__init__()
        self.side = side
        self.sequence = side == "First pose"
        self.empty = "None" if self.sequence else ""
        self.ignored = set(access.get("Ignored fingers", []))
        self.allowed = self.sequence or access.get("Hands", "Both") in ("Both", side)
        self.contact = access.get("Contact", "Thumb to tip")
        self.extra = set()
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(5)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.base = VisualChoice(side)
        self.base.setAccessibleName(side if self.sequence else side + " hand")
        self.grid.addWidget(self.base, 0, 0, 1, 2)
        self.add = QPushButton("Fingers")
        self.add.setCheckable(True)
        self.add.setAccessibleName(side + " · Choose raised fingers")
        self.add.setToolTip("Choose any combination of raised fingers on this hand.")
        self.grid.addWidget(self.add, 0, 2)
        self.only = QPushButton("Use this hand only")
        self.only.setAccessibleName("Use the " + side.lower() + " hand only")
        self.only.setToolTip("Clear the other hand and remove movements that require both hands.")
        self.only.clicked.connect(lambda: self.solo.emit(self.side))
        self.grid.addWidget(self.only, 4, 0, 1, 3)
        self.buttons = {}
        for tip in FingerSets.NAMES:
            button = QPushButton()
            button.setCheckable(True)
            name = FingerSets.NAMES[tip]
            Art.decorate(button, name, "Toggle the raised " + name.lower() + " finger.", 28)
            button.setIcon(Art.icon(name, side))
            button.clicked.connect(lambda checked, i=tip: self.toggle(i))
            self.buttons[tip] = button
            self.grid.addWidget(button, 1, 0)
        self.base.currentIndexChanged.connect(self.choose)
        self.add.clicked.connect(self.render)
        self.load(self.empty)

    def load(self, pose):
        tips = FingerSets.TIPS.get(pose, ())
        if pose == "Open palm":
            tips = ()
        first = FingerSets.POSES[tips[:1]] if tips else pose
        self.extra = set(tips[1:])
        self.base.blockSignals(True)
        self.base.clear()
        self.base.addItem("None" if self.sequence else "Not used", self.empty)
        for tip, name in FingerSets.NAMES.items():
            key = FingerSets.POSES[(tip,)]
            if key == first or (self.allowed and name not in self.ignored):
                self.base.addItem(name, key)
        if self.allowed or first == "Open palm":
            self.base.addItem("Open palm", "Open palm")
        if not self.sequence:
            for key in Combinations.PINCHES:
                available = (self.allowed and key.split()[0] not in self.ignored
                             and self.contact != "No pinch"
                             and (self.contact != "Index to middle" or key == "Index pinch"))
                if available or key == first:
                    self.base.addItem(key, key)
        if first == "One finger":
            self.base.addItem("Any single finger", first)
        self.base.setCurrentIndex(self.base.findData(first))
        self.base.blockSignals(False)
        self.base.describe(self.base.currentText())
        self.add.setChecked(False)
        self.render()

    def primary(self):
        tips = FingerSets.TIPS.get(self.base.currentData(), ())
        return tips[0] if len(tips) == 1 else None

    def currentData(self):
        if self.extra:
            return FingerSets.POSES[tuple(sorted(self.extra | {self.primary()}))]
        return self.base.currentData()

    def choose(self):
        if self.primary() is None:
            self.extra.clear()
        else:
            self.extra.discard(self.primary())
        self.add.setChecked(False)
        self.render()
        self.changed.emit()

    def toggle(self, tip):
        tips = set(FingerSets.TIPS.get(self.currentData(), ()))
        tips.symmetric_difference_update({tip})
        expanded = self.add.isChecked()
        self.load(FingerSets.POSES[tuple(sorted(tips))] if tips else self.empty)
        self.add.setChecked(expanded)
        self.render()
        self.changed.emit()

    def render(self):
        expanded = self.add.isChecked()
        self.add.setVisible(self.allowed and any(n not in self.ignored for n in FingerSets.NAMES.values()))
        self.add.setText("Done" if expanded else "Fingers")
        tips = set(FingerSets.TIPS.get(self.currentData(), ()))
        self.only.setVisible(expanded and not self.sequence)
        self.only.setEnabled(bool(tips))
        position = 0
        for tip, button in self.buttons.items():
            name = FingerSets.NAMES[tip]
            selected = tip in tips
            visible = ((expanded and (name not in self.ignored or selected))
                       or (not expanded and tip in self.extra))
            button.setVisible(visible)
            if visible:
                button.setChecked(selected)
                button.setText(name + ("  ✓" if expanded else "  ×") if selected else name)
                button.setAccessibleName(self.side + " · " + name + " raised")
                column = 0 if position % 2 == 0 else 2
                self.grid.addWidget(button, 1 + position // 2, column, 1, 2 if column == 0 else 1)
                position += 1
