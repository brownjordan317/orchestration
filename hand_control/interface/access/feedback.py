from PySide6.QtWidgets import QApplication

from ...accessibility.announcer import Announcer
from ..theme import Theme
from ..visuals import Skeleton
from ..builder.animation import GestureClip


class Feedback(Announcer):
    @staticmethod
    def style(prefs):
        scale = prefs["Text scale"]/100
        size = int(14*scale)
        extra = f"QWidget {{font-size:{size}px;}} QLabel#muted {{font-size:{max(13,size-1)}px;}}"
        if prefs["Large targets"]:
            extra += "QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit {min-height:32px;} QCheckBox::indicator {width:23px;height:23px;}"
        if prefs["High contrast"]:
            extra += """
            QWidget, QFrame#panel, QTabWidget::pane, QScrollArea {background:#101820;color:#ffffff;}
            QCheckBox::indicator {border:2px solid #ffffff;border-radius:3px;background:#101820;}
            QCheckBox::indicator:checked {background:#ffdf65;border:3px solid #5480b2;}
            QLabel,QLabel#muted,QLabel#number,QLabel#heading,QLabel#subheading,QCheckBox,QTabBar::tab {color:white;}
            QLabel#status,QTabBar::tab:selected,QListWidget::item:selected {background:#ffe783;color:#101820;}
            QPushButton,QSpinBox,QDoubleSpinBox,QComboBox,QLineEdit,QPushButton#primary {background:#203955;color:white;border:2px solid #fff;}
            QFrame#tileMenu {background:#101820;border:2px solid white;}
            QPushButton:checked {background:#ffe783;color:#101820;border:3px solid white;}
            QPushButton:hover {background:#3a5474;color:white;}
            QPushButton:disabled {color:#b2c1cc;background:#354554;}
            QComboBox QAbstractItemView {background:#101820;color:#fff;}
            """
        extra += "QTabBar::tab:focus {border-bottom:3px solid #e18d26;} QPushButton:focus,QComboBox:focus,QLineEdit:focus,QSpinBox:focus {border:2px solid #cf730a;}"
        Skeleton.COLORS = {"Left":"#8edbff","Right":"#ffd36c"} if prefs["Color safe"] else {"Left":"#62d6f3","Right":"#cbfa74"}
        GestureClip.COLORS = tuple(Skeleton.COLORS.values())
        QApplication.instance().setStyleSheet(Theme.STYLE+extra)
