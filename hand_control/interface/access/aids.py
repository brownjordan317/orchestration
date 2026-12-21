from PySide6.QtCore import Qt, QTimer, QObject, QEvent
from shiboken6 import isValid
from PySide6.QtGui import QCursor, QGuiApplication, QPainter, QColor, QPen
from PySide6.QtWidgets import (QApplication,QLabel,QWidget,QAbstractButton,QComboBox,QAbstractSpinBox,
                               QScrollArea,QTabBar,QListWidget)


class Magnifier(QLabel):
    def __init__(self):
        super().__init__(None,Qt.FramelessWindowHint | Qt.Tool | Qt.WindowStaysOnTopHint |
                        Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(190,132)
        self.setAccessibleName("Cursor magnifier")

    def refresh(self):
        point = QCursor.pos()
        screen = QGuiApplication.screenAt(point)
        if not screen:
            self.hide()
            return
        rect = screen.geometry()
        pos = point-rect.topLeft()
        img = screen.grabWindow(0,pos.x()-47,pos.y()-33,95,66)
        if img.isNull():
            self.hide()
            return
        zoom = img.scaled(190,132)
        zoom.setDevicePixelRatio(1)
        painter = QPainter(zoom)
        painter.setPen(QPen(QColor("#ec7833"),2))
        painter.drawEllipse(89,60,12,12)
        painter.end()
        self.setPixmap(zoom)
        x = point.x()+58 if point.x()+255 < rect.right() else point.x()-250
        self.move(x,max(rect.top(),min(point.y()-66,rect.bottom()-132)))
        self.show()


class Scanner(QObject):
    """Single-switch access within the dashboard. Space activates the highlighted item."""

    def __init__(self, dashboard):
        super().__init__(dashboard)
        self.window = dashboard
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.advance)
        self.item = None
        self.choice = False
        QApplication.instance().installEventFilter(self)

    def advance(self):
        if not self.window.isActiveWindow():
            return
        if self.item is not None and (not isValid(self.item) or not self.item.isVisible()):
            self.item = None
            self.choice = False
        if self.choice and self.item and self.item.isVisible():
            if isinstance(self.item,QComboBox) and self.item.count():
                self.item.setCurrentIndex((self.item.currentIndex()+1)%self.item.count())
            elif isinstance(self.item,QAbstractSpinBox):
                if self.item.value()>=self.item.maximum():
                    self.item.setValue(self.item.minimum())
                else:
                    self.item.stepUp()
            return
        choices = []
        for widget in self.window.findChildren(QWidget):
            if isinstance(widget,(QComboBox,QTabBar,QListWidget)) and not widget.count():
                continue
            if not widget.isVisible() or not widget.isEnabled():
                continue
            if isinstance(widget,(QAbstractButton,QComboBox,QAbstractSpinBox,QTabBar,QListWidget)) and widget.focusPolicy()!=Qt.NoFocus:
                choices.append(widget)
        if not choices:
            return
        i = (choices.index(self.item)+1)%len(choices) if self.item in choices else 0
        self.item = choices[i]
        self.item.setFocus(Qt.TabFocusReason)
        area = self.item.parentWidget()
        while area:
            if isinstance(area,QScrollArea):
                area.ensureWidgetVisible(self.item)
                break
            area = area.parentWidget()

    def eventFilter(self, obj, event):
        if self.timer.isActive() and self.window.isActiveWindow() and event.type()==QEvent.KeyPress and event.key()==Qt.Key_Space:
            if event.isAutoRepeat():
                return True
            item = self.item
            if item is None or not isValid(item) or not item.isVisible():
                return False
            if isinstance(item,(QComboBox,QTabBar,QListWidget)) and not item.count():
                self.choice = False
                return True
            if isinstance(item,QAbstractButton):
                item.click()
            elif isinstance(item,QTabBar):
                item.setCurrentIndex((item.currentIndex()+1)%item.count())
            elif isinstance(item,QListWidget):
                item.setCurrentRow((item.currentRow()+1)%item.count())
            else:
                self.choice = not self.choice
            return True
        return False
