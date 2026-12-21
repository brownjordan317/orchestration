from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class Practice(QWidget):
    """A private cursor and a draggable target. This widget sends no OS events."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(245)
        self.setAccessibleName("Practice field with a draggable square and scroll counter")
        self.reset()

    def reset(self):
        self.x,self.y = 110.,110.
        self.target = QPointF(200,110)
        self.drag = self.down = False
        self.result = "Move the dot onto the square. Click or drag it."
        self.scroll = 0
        self.update()

    def accept(self, event):
        dx,dy = event.get("move",(0,0))
        self.x = max(9,min(self.width()-9,self.x+dx))
        self.y = max(9,min(self.height()-46,self.y+dy))
        hit = abs(self.x-self.target.x()) < 32 and abs(self.y-self.target.y()) < 32
        if event.get("hold") and not self.down:
            self.drag = hit
            self.result = "Target pressed" if hit else "Pressed outside the square"
        self.down = bool(event.get("hold"))
        if self.down and self.drag:
            self.target = QPointF(self.x,self.y)
        if event.get("click"):
            self.result = "Target clicked" if hit else "Click outside the square"
        self.scroll += event.get("scroll",0)
        for k in ("shortcut","mac","window","navigate","feedback"):
            if k in event:
                self.result = str(event[k])
                break
        self.setAccessibleDescription(self.result)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(),QColor("#122d2b"))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#b9f278" if self.down else "#57c2ab"))
        p.drawRoundedRect(QRectF(self.target.x()-32,self.target.y()-32,64,64),13,13)
        p.setPen(QPen(QColor("#17342d"),2))
        p.setBrush(QColor("#fff2ab"))
        p.drawEllipse(QPointF(self.x,self.y),9,9)
        p.setPen(QColor("#ffffff"))
        p.drawText(self.rect().adjusted(12,0,-12,-13),Qt.AlignBottom|Qt.AlignLeft,
                   f"{self.result}     •     Scroll {self.scroll:+d}")
        p.end()
