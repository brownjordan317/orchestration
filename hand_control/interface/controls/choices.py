from PySide6.QtCore import Qt, QSize, QPoint, QEvent
from PySide6.QtWidgets import (QComboBox, QPushButton, QFrame, QGridLayout, QVBoxLayout,
                               QScrollArea, QLabel, QWidget, QButtonGroup, QSizePolicy)
from .art import Art


class ChoiceHelp:
    TEXT = {
        "Not used":"Leave this hand free for another control.",
        "No movement":"Hold the pose without moving either hand.",
        "Move pointer":"Move your pointing hand to steer the cursor.",
        "Reposition":"Move your hand without moving the cursor.",
        "Drag":"Keep the mouse button down while moving.",
        "Left click":"Tap to select. Hold the pinch to drag.",
        "Middle click":"Hold and move to pan in apps that support it.",
        "Right click":"Open the context menu at the pointer.",
        "Right higher":"Raise the right contact above the left to increase the rate.",
        "Right lower":"Lower the right contact below the left to increase the rate.",
        "Pull apart":"Increase the distance between both contact points.",
        "Bring together":"Move both contact points toward one another.",
        "Mouse":"Point, click, lift or drag.", "Hold a key":"Hold a modifier until the pose ends.",
        "Navigation":"Move through pages, tabs or browsing history.",
        "Editing":"Zoom, rotate or undo.", "Spaces":"Switch macOS desktops and full-screen windows.",
        "Windows":"Change the active app or window.", "Media":"Control playback and volume.",
        "Slides":"Start, end or move through a presentation.",
        "Both":"Use both hands together.", "Left":"Use only the left hand.", "Right":"Use only the right hand.",
        "Full":"Use a wide, comfortable movement range.", "Small":"Cover the screen with shorter motions.",
        "Very small":"Use very short movements with more pointer gain.",
        "No pinch":"Use raised fingers or an alternative input.",
        "Thumb to tip":"Touch the tip of your thumb to a fingertip.",
        "Thumb to knuckle":"Touch the thumb to a middle finger joint.",
        "Index to middle":"Bring the index and middle fingertips together.",
    }

    @classmethod
    def describe(cls, name):
        if name in cls.TEXT:
            return cls.TEXT[name]
        if name.endswith(" pinch"):
            return "Touch your thumb to your " + name.split()[0].lower() + " fingertip."
        if name in ("Thumb","Index","Middle","Ring","Pinky"):
            return "Raise the " + name.lower() + " finger. Choose Fingers to add more."
        if name.startswith("Swipe"):
            return name + " in one long movement. Distance matters more than speed."
        if name.startswith("Turn"):
            return name + " around the midpoint between your hands."
        return name


class TileMenu(QFrame):
    """A touch and keyboard menu with real, screen-reader-visible buttons."""

    def __init__(self, owner):
        super().__init__(owner, Qt.Popup)
        self.owner = owner
        self.setObjectName("tileMenu")
        self.setAccessibleName(owner.accessibleName())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14,14,14,14)
        title = QLabel(owner.accessibleName())
        title.setObjectName("heading")
        layout.addWidget(title)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(2,2,2,2)
        self.scroll.setWidget(body)
        layout.addWidget(self.scroll, 1)
        self.help = QLabel()
        self.help.setWordWrap(True)
        self.help.setMinimumHeight(self.fontMetrics().height()*2+6)
        layout.addWidget(self.help)
        self.tiles = []
        bounds = owner.screen().availableGeometry().adjusted(10,10,-10,-10)
        fm = owner.fontMetrics()
        width = max(164, max(fm.horizontalAdvance(owner.itemText(i)) for i in range(owner.count()))+72)
        self.columns = max(1, min(3, owner.count(), (bounds.width()-52)//width))
        for i in range(owner.count()):
            text = owner.itemText(i)
            tile = QPushButton(text)
            tile.setCheckable(True)
            tile.setChecked(i == owner.currentIndex())
            tile.setMinimumHeight(max(54, fm.height()+26))
            tile.setFocusPolicy(Qt.StrongFocus)
            tile.setIcon(owner.itemIcon(i))
            tile.setIconSize(QSize(36,36))
            tile.setAccessibleName(text)
            tip = ChoiceHelp.describe(text)
            tile.setAccessibleDescription(tip)
            tile.setToolTip(tip)
            tile.clicked.connect(lambda checked=False, index=i:self.choose(index))
            self.tiles.append(tile)
            tile.installEventFilter(self)
            grid.addWidget(tile,i//self.columns,i%self.columns)
        self.resize(min(bounds.width(),width*self.columns+52),
                    min(bounds.height(), grid.sizeHint().height()+fm.height()*4+66))
        origin = owner.mapToGlobal(QPoint(0,owner.height()+4))
        self.move(max(bounds.left(),min(origin.x(),bounds.right()-self.width())),
                  max(bounds.top(),min(origin.y(),bounds.bottom()-self.height())))

    def choose(self, index):
        self.close()
        self.owner.setCurrentIndex(index)
        self.owner.activated.emit(index)
        self.owner.setFocus()

    def showEvent(self, event):
        super().showEvent(event)
        self.tiles[max(0,self.owner.currentIndex())].setFocus()

    def hideEvent(self, event):
        super().hideEvent(event)
        self.owner.menu = None
        self.deleteLater()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Enter,QEvent.FocusIn):
            self.help.setText(obj.accessibleDescription())
            if event.type() == QEvent.FocusIn:
                self.scroll.ensureWidgetVisible(obj)
        if event.type() == QEvent.KeyPress:
            key = event.key()
            delta = {Qt.Key_Left:-1,Qt.Key_Right:1,Qt.Key_Down:self.columns,Qt.Key_Up:-self.columns}
            if key in delta:
                self.tiles[(self.tiles.index(obj)+delta[key])%len(self.tiles)].setFocus()
                return True
            if key in (Qt.Key_Return,Qt.Key_Enter):
                obj.click()
                return True
            if key == Qt.Key_Escape:
                self.close()
                self.owner.setFocus()
                return True
        return super().eventFilter(obj,event)


class VisualChoice(QComboBox):
    def __init__(self, side="Right"):
        super().__init__()
        self.side = side
        self.menu = None
        self.setIconSize(QSize(25,25))
        self.setFocusPolicy(Qt.StrongFocus)
        self.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
        self.currentTextChanged.connect(self.describe)

    def describe(self, text):
        tip = ChoiceHelp.describe(text)
        self.setToolTip(tip)
        self.setAccessibleDescription(tip)

    def addItem(self, text, data=None):
        super().addItem(Art.icon(text,self.side), text, data)

    def addItems(self, names):
        for name in names:
            self.addItem(name)

    def wheelEvent(self, event):
        # Scrolling a settings page must not silently rebind a gesture.
        event.ignore()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            self.showPopup()
            return
        super().keyPressEvent(event)

    def showPopup(self):
        if self.count() and self.menu is None:
            self.menu = TileMenu(self)
            self.menu.show()

    def hidePopup(self):
        if self.menu:
            self.menu.close()
        super().hidePopup()


class ChoiceRow(QWidget):
    """Visible alternatives linked to the same value as a compact selector."""

    def __init__(self, model):
        super().__init__()
        self.model = model
        self.group = QButtonGroup(self)
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0,0,0,0)
        self.setAccessibleName(model.accessibleName())
        for i in range(model.count()):
            name = model.itemText(i)
            tile = QPushButton(name)
            tile.setCheckable(True)
            tile.setMinimumHeight(48)
            Art.decorate(tile, name, ChoiceHelp.describe(name), 32)
            tile.setAccessibleName(model.accessibleName()+" · "+name)
            self.group.addButton(tile,i)
            self.grid.addWidget(tile,0,i)
        self.group.idClicked.connect(model.setCurrentIndex)
        model.currentIndexChanged.connect(self.sync)
        model.setParent(self)
        model.hide()
        self.sync(model.currentIndex())

    def sync(self, index):
        if self.group.button(index):
            self.group.button(index).setChecked(True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        buttons = self.group.buttons()
        cols = max(1,min(len(buttons),self.width()//(max(b.sizeHint().width() for b in buttons)+6)))
        if getattr(self,"cols",None) != cols:
            self.cols = cols
            for i,b in enumerate(buttons):
                self.grid.addWidget(b,i//cols,i%cols)
