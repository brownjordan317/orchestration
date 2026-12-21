from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QVBoxLayout, QWidget)

from ...actions.rotation import Rotation
from ...platforms.foreground import Foreground


class AppRule(QWidget):
    """One exact app identifier and its two editable shortcuts."""

    def __init__(self, owner, app, pair):
        super().__init__()
        layout = QGridLayout(self)
        layout.setContentsMargins(0, 4, 0, 10)
        self.app = QLineEdit(app)
        self.app.setAccessibleName("Application ID")
        self.app.setPlaceholderText("Bundle ID or X11 window class")
        layout.addWidget(self.app, 0, 0, 1, 2)
        remove = QPushButton("×")
        remove.setAccessibleName("Remove rotation for " + (app or "this app"))
        remove.clicked.connect(lambda: owner.remove(self))
        layout.addWidget(remove, 0, 2)
        self.preset = QComboBox()
        self.preset.setAccessibleName("Shortcut preset")
        self.preset.addItems(["Custom", *Rotation.PRESETS])
        self.left, self.right = QLineEdit(pair[0]), QLineEdit(pair[1])
        for i, (field, title) in enumerate(((self.left, "Rotate left"), (self.right, "Rotate right"))):
            field.setAccessibleName(title)
            field.setPlaceholderText(title)
            field.textEdited.connect(lambda: self.preset.setCurrentIndex(0))
            layout.addWidget(QLabel(title), 2, i)
            layout.addWidget(field, 3, i)
        layout.addWidget(self.preset, 1, 0, 1, 2)
        for name, keys in Rotation.PRESETS.items():
            if tuple(pair) == keys:
                self.preset.setCurrentText(name)
        self.preset.currentTextChanged.connect(self.choose)

    def choose(self, preset):
        if preset in Rotation.PRESETS:
            left, right = Rotation.PRESETS[preset]
            self.left.setText(left)
            self.right.setText(right)


class RotationEditor(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.foreground = Foreground()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        bar = QHBoxLayout()
        layout.addLayout(bar)
        for title, handler in (("+ Add app", lambda: self.add()), ("Detect app in 3s", self.detect),
                               ("Restore presets", self.restore)):
            button = QPushButton(title)
            button.clicked.connect(handler)
            bar.addWidget(button)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        self.list = QVBoxLayout()
        layout.addLayout(self.list)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.capture)

    def detect(self):
        self.hint.setText("Switch to the app you want to use within 3 seconds.")
        self.timer.start(3000)

    def capture(self):
        app = self.foreground.current()
        if not app or self.window().isActiveWindow():
            self.hint.setText("Could not identify another app. Enter its ID manually. Wayland may hide focus.")
            return
        if any(row.app.text().strip().casefold() == app.casefold() for row in self.rows):
            self.hint.setText(app + " is already listed.")
            return
        self.add(app)
        self.hint.setText("Detected " + app + ". Choose a preset or enter both shortcuts.")

    def add(self, app="", pair=None):
        row = AppRule(self, app, pair or ("", ""))
        self.rows.append(row)
        self.list.addWidget(row)
        if pair is None:
            row.app.setFocus()

    def remove(self, row):
        self.rows.remove(row)
        self.list.removeWidget(row)
        row.hide()
        row.deleteLater()

    def load(self, config):
        self.timer.stop()
        self.hint.setText("Remove an app with × to disable rotation there. Save profile to apply changes.")
        for row in self.rows[:]:
            self.remove(row)
        for app, pair in config.get("App rotation", Rotation.defaults()).items():
            self.add(app, pair)

    def restore(self):
        self.load({})

    def apply(self, config):
        rules = {}
        for row in self.rows:
            app = row.app.text().strip()
            if app in rules:
                raise ValueError("Each application can have only one rotation rule.")
            rules[app] = [row.left.text().strip(), row.right.text().strip()]
        Rotation.load({"App rotation": rules})
        if rules != Rotation.defaults() or "App rotation" in config:
            config["App rotation"] = rules

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)
