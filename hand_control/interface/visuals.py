from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import QColor, QCursor, QImage, QPainter, QPen, QFont
from PySide6.QtWidgets import QWidget


from ..gestures.radial import RadialMenu


class WheelView:
    @staticmethod
    def draw(p, center, selection):
        p.save()
        p.translate(center)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(12, 29, 29, 206))
        p.drawEllipse(QPointF(0, 0), 110, 110)
        p.setFont(QFont("Helvetica", 11, QFont.Bold))
        for direction, (x, y) in RadialMenu.OFFSETS.items():
            active = selection == direction
            rect = QRectF(x-43, y-17, 86, 34)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#cbfa74" if active else "#284e49"))
            p.drawRoundedRect(rect, 16, 16)
            p.setPen(QColor("#132321" if active else "#ffffff"))
            p.drawText(rect, Qt.AlignCenter, RadialMenu.ITEMS[direction])
        p.restore()


class Skeleton(QWidget):
    CHAINS = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12),
              (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (17, 0))
    COLORS = {"Left": "#62d6f3", "Right": "#cbfa74"}
    EXAMPLE = [(0, 109), (-36, 90), (-64, 60), (-88, 20), (-112, 2),
               (-41, 5), (-49, -43), (-54, -82), (-59, -110),
               (-6, -3), (-7, -65), (-6, -108), (-4, -137),
               (25, 5), (34, -48), (41, -81), (46, -107),
               (52, 22), (67, -11), (78, -33), (86, -54)]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(350, 250)
        self.frame = None
        self.hands = {}
        self.extent = (640, 480)
        self.message = "Camera off"
        self.video = True
        self.wheel = None

    def show_frame(self, frame, hands, message="", extent=None):
        self.frame, self.hands, self.message = frame, hands, message
        if frame is not None:
            self.extent = frame.shape[1], frame.shape[0]
        elif extent:
            self.extent = extent
        self.update()

    @classmethod
    def hand(cls, painter, points, color):
        painter.setPen(QPen(QColor(color), 2.3, Qt.SolidLine, Qt.RoundCap))
        for chain in cls.CHAINS:
            for a, b in zip(chain, chain[1:]):
                painter.drawLine(points[a], points[b])
        painter.setBrush(QColor("#142723"))
        for i, pt in enumerate(points):
            radius = 4.3 if i in (0, 4, 8, 12, 16, 20) else 2.6
            painter.drawEllipse(pt, radius, radius)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor("#132321"))
        p.setPen(QPen(QColor("#30413e"), 1.8))
        for x in range(12, w, 24):
            for y in range(12, h, 24):
                p.drawPoint(x, y)
        fw, fh = self.extent
        scale = min(w/fw, h/fh)
        x0, y0 = (w-fw*scale)/2, (h-fh*scale)/2
        if self.frame is not None and self.video:
            f = self.frame
            img = QImage(f.data, fw, fh, f.strides[0], QImage.Format_BGR888)
            p.setOpacity(.76)
            p.drawImage(QRectF(x0, y0, fw*scale, fh*scale), img)
            p.setOpacity(1)
        if self.frame is None and not self.hands and self.message == "Camera off":
            k = min(w/650, h/410)
            for side, sign in (("Left", -1), ("Right", 1)):
                pts = [QPointF(w/2+sign*(149+x+.14*y)*k, h/2+(y-.09*x)*k)
                       for x, y in self.EXAMPLE]
                self.hand(p, pts, self.COLORS[side])
        for side, hand in self.hands.items():
            pts = [QPointF(x0+pt[0]*scale, y0+pt[1]*scale) for pt in hand]
            self.hand(p, pts, self.COLORS[side])
        if self.wheel:
            WheelView.draw(p, QPointF(w/2, h/2), self.wheel)
        if self.message:
            p.setPen(QColor("#e7f2ed"))
            p.setFont(QFont("Helvetica", 12, QFont.Medium))
            p.drawText(self.rect().adjusted(14, 10, -14, -18), Qt.AlignBottom | Qt.AlignHCenter, self.message)
        p.end()


class Overlay(QWidget):
    """Click-through cursor ring. Never takes focus from the target application."""

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                         Qt.Tool | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.wheel = None
        self.resize(58, 58)
        self.color = "#cfef88"
        self.progress = 0

    def refresh(self, pipeline):
        state = pipeline.manager.state.value
        color = {"Dragging": "#64aaff", "Scrolling": "#c38cff"}.get(state, "#83e693")
        if not pipeline.identity.scores:
            color = "#f46e69"
        if state == "Occluded" or pipeline.identity.uncertain:
            color = "#ffba52"
        self.color = color
        self.progress = pipeline.progress
        pos = QCursor.pos()
        wheel = getattr(pipeline.mode, "wheel", None)
        self.wheel = (wheel.selection or "center") if wheel else None
        radius = 135 if wheel else 29
        self.resize(radius*2, radius*2)
        self.move(pos.x()-radius, pos.y()-radius)
        if not self.isVisible():
            self.show()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.wheel:
            WheelView.draw(p, QPointF(135, 135), self.wheel)
            p.translate(106, 106)
        p.setPen(QPen(QColor(0, 0, 0, 115), 5))
        p.drawEllipse(QPointF(29, 29), 20, 20)
        p.setPen(QPen(QColor(self.color), 2))
        p.drawEllipse(QPointF(29, 29), 20, 20)
        p.setPen(QPen(QColor(self.color), 4))
        p.drawArc(QRectF(5, 5, 48, 48), 90*16, -round(360*16*self.progress))
        p.end()
