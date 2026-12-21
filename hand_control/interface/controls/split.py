from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QTabBar, QSizePolicy

from .art import Art


class AdaptiveSplit(QWidget):
    """Side-by-side panes become navigable tabs when either pane needs more room."""

    def __init__(self, names, sizes, breakpoint):
        super().__init__()
        self.breakpoint = breakpoint
        self.compact = False
        self.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        self.tabs = QTabBar()
        self.tabs.setAccessibleName("Section")
        self.tabs.setUsesScrollButtons(True)
        self.tabs.hide()
        layout.addWidget(self.tabs)
        row = QHBoxLayout()
        row.setSpacing(16)
        layout.addLayout(row,1)
        self.panes = []
        for name,size in zip(names,sizes):
            self.tabs.addTab(Art.icon(name),name)
            pane = QWidget()
            pane.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Ignored)
            col = QVBoxLayout(pane)
            col.setContentsMargins(0,0,0,0)
            self.panes.append(pane)
            row.addWidget(pane,size)
        self.tabs.currentChanged.connect(self.arrange)

    def column(self,index):
        return self.panes[index].layout()

    def arrange(self,*_):
        self.compact = self.width() < self.breakpoint*max(1,self.fontMetrics().height()/17)
        self.tabs.setVisible(self.compact)
        for index,pane in enumerate(self.panes):
            pane.setVisible(not self.compact or index == self.tabs.currentIndex())

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.arrange()

    def changeEvent(self,event):
        super().changeEvent(event)
        if event.type() == QEvent.FontChange and hasattr(self,"panes"):
            self.arrange()
