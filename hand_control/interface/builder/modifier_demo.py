from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QButtonGroup

from ..controls.art import Art
from .animation import GestureClip


class ModifierDemo(QFrame):
    """A live diagram driven by the same bindings as the modifier controls."""

    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.setObjectName("panel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18,18,18,18)
        layout.setSpacing(12)
        self.heading = QLabel("Try a combination")
        self.heading.setObjectName("heading")
        layout.addWidget(self.heading)
        self.clip = GestureClip({"Left":"Index pinch","Right":"Ring pinch","Motion":"Move pointer"},True)
        layout.addWidget(self.clip)
        self.choices = QButtonGroup(self)
        self.row = QHBoxLayout()
        layout.addLayout(self.row)
        self.choices.idClicked.connect(self.refresh)
        self.steps = []
        for i in range(3):
            row = QHBoxLayout()
            icon = QLabel()
            icon.setFixedSize(42,42)
            row.addWidget(icon)
            label = QLabel()
            label.setWordWrap(True)
            row.addWidget(label,1)
            self.steps.append((icon,label))
            layout.addLayout(row)
            if i < 2:
                arrow = QLabel()
                arrow.setPixmap(Art.icon("down").pixmap(17,17))
                layout.addWidget(arrow,0,Qt.AlignLeft)
        layout.addStretch()
        self.config = {}
        self.finger = "ring"
        self.buttons = []
        for i in range(4):
            b = QPushButton()
            b.setCheckable(True)
            self.buttons.append(b)
            self.choices.addButton(b,i)
            self.row.addWidget(b)
        self.buttons[0].setChecked(True)

    def load(self, config):
        self.config = config
        boxes = self.panel.right if self.panel.method.currentIndex() == 0 else self.panel.boxes
        if not boxes[self.finger].currentData():
            self.finger = next((f for f,box in boxes.items() if box.currentData()),self.finger)
        bindings = config.get("Either hand", {}) | config.get("Left hand", {})
        self.clicks = [(name.split()[-1],action) for name, action in bindings.items()
                       if action in ("Left click","Middle click","Right click")]
        self.refresh()

    def refresh(self, *_):
        two = self.panel.method.currentIndex() == 0
        boxes = self.panel.right if two else self.panel.boxes
        assigned = [f for f,box in boxes.items() if box.currentData()]
        if self.finger not in boxes:
            self.finger = next(iter(boxes))
        finger = self.finger
        self.panel.fingers[self.panel.method.currentIndex()].button(list(boxes).index(finger)).setChecked(True)
        key = boxes[finger].currentText()
        enabled = bool(boxes[finger].currentData())
        clicks = [(f,a) for f,a in self.clicks if two or f not in assigned]
        for i,b in enumerate(self.buttons):
            b.setVisible(i<len(clicks))
            if i<len(clicks):
                f,a = clicks[i]
                b.setText(f.capitalize())
                Art.decorate(b,a,"Preview " + a.lower() + " with a left " + f + " pinch.")
        idx = self.choices.checkedId()
        if idx < 0 or idx >= len(clicks):
            self.buttons[0].setChecked(True)
            idx = 0
        primary,action = clicks[idx] if clicks else ("index","Choose a left click binding")
        pose = finger.capitalize()+" pinch"
        left = primary.capitalize()+" pinch"
        self.clip.recipe = {"Left":left,"Right":pose if two else "",
                            "Motion":"Move pointer" if two else "Pinch",
                            "Extra": "" if two or not enabled else pose}
        self.heading.setText("Preview a click" if enabled else "How it works")
        first = ("Right " + finger + " pinch" if two else "Left " + finger + " to thumb")
        if not enabled:
            first = finger.capitalize() + " pinch · choose a key"
        result = key + " + " + action if enabled and clicks else action
        steps = [(pose,first + ("  ·  " + key if enabled else "")),
                 (left,"Left " + primary + " pinch" if clicks else "Assign a click first"),
                 (action,result)]
        for (icon,label),(symbol,text) in zip(self.steps,steps):
            icon.setPixmap(Art.icon(symbol,"Right" if two and label is self.steps[0][1] else "Left").pixmap(40,40))
            label.setText(text)
        self.clip.setAccessibleName(" then ".join(text for _,text in steps))
        self.clip.update()
