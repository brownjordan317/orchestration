from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QBoxLayout, QHBoxLayout, QWidget

from .controls.choices import VisualChoice
from ..actions.modifiers import ClickModifiers


class ActionPicker(QWidget):
    """Browse the actions available in this mode without changing saved names."""

    changed = Signal()
    GROUPS = {
        "Mouse": ("Move pointer", "Reposition", "Left click", "Right click", "Middle click", "Drag"),
        "Hold a key": tuple(ClickModifiers.HOLDS),
        "Navigation": ("Back", "Forward", "Previous tab", "Next tab", "Page up", "Page down", "Scroll up", "Scroll down"),
        "Editing": ("Undo", "Zoom in", "Zoom out", "Rotate left", "Rotate right"),
        "Windows": ("Previous app", "Next app", "Previous window", "Next window", "Show desktop"),
        "Spaces": ("Previous Space", "Next Space", "Mission Control", "App Exposé"),
        "Media": ("Play pause", "Previous track", "Next track", "Volume up", "Volume down", "Mute", "Media wheel"),
        "Slides": ("Start slides", "End slides", "Previous slide", "Next slide", "First slide", "Last slide"),
    }

    def __init__(self, choices, label="Action"):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.category = VisualChoice()
        self.action = VisualChoice()
        self.category.setAccessibleName(label + " category")
        self.action.setAccessibleName(label)
        self.setFocusProxy(self.category)
        layout.addWidget(self.category, 2)
        layout.addWidget(self.action, 3)
        self.groups = {}
        for group, names in self.GROUPS.items():
            available = [name for name in names if name in choices]
            if available:
                self.groups[group] = available
        self.lookup = {name: group for group, names in self.groups.items() for name in names}
        for name in choices:
            if name not in self.lookup:
                self.groups.setdefault("Other", []).append(name)
                self.lookup[name] = "Other"
        self.category.addItems(list(self.groups))
        self.load(choices[0])
        self.category.currentTextChanged.connect(self._switch)
        self.action.currentTextChanged.connect(self._notify)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 325 * max(1,self.fontMetrics().height()/17)
        self.layout().setDirection(QBoxLayout.TopToBottom if compact else QBoxLayout.LeftToRight)

    def _notify(self):
        self.changed.emit()

    def _switch(self, group):
        self.setCurrentText(self.groups[group][0])

    def load(self, name):
        with QSignalBlocker(self.category), QSignalBlocker(self.action):
            self.action.clear()
            if name == "Disabled":
                self.category.setCurrentIndex(-1)
                self.category.setPlaceholderText("Choose group")
                self.action.addItem(name)
                return
            group = self.lookup[name]
            self.category.setCurrentText(group)
            self.action.addItems(self.groups[group])
            self.action.setCurrentText(name)

        self.category.describe(group)
        self.action.describe(name)

    def setCurrentText(self, name):
        if name != self.currentText():
            self.load(name)
            self.changed.emit()

    def currentText(self):
        return self.action.currentText()

    def currentData(self):
        return self.currentText()
