from copy import deepcopy
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QFormLayout,QLabel,QLineEdit,
    QPushButton,QCheckBox,QComboBox,QSpinBox,QListWidget,QStackedWidget,QScrollArea,QFileDialog,QFrame,QTabBar)
from ...accessibility.preferences import Preferences
from ...platforms.startup import Startup
from ...gestures.combinations import Combinations
from ..controls.art import Art
from ..controls.choices import ChoiceRow
from ..action_picker import ActionPicker
from .practice import Practice
from .rotation import RotationEditor


class AccessPanel(QWidget):
    """Small, named pages keep setup and everyday controls separate."""

    requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.fields = {}
        self.choice_rows = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        header = QHBoxLayout()
        self.name = QLineEdit()
        self.name.setAccessibleName("Profile name")
        self.name.setPlaceholderText("Name your profile")
        self.section_title = self.label("Accessibility","heading")
        header.addWidget(self.section_title)
        header.addStretch()
        header.addWidget(self.label("Profile","muted"))
        header.addWidget(self.name)
        header.addWidget(self.button("Save profile","save",True))
        layout.addLayout(header)
        self.sections = QTabBar()
        self.sections.setAccessibleName("Accessibility sections")
        self.sections.setUsesScrollButtons(True)
        self.sections.hide()
        layout.addWidget(self.sections)
        row = QHBoxLayout()
        row.setSpacing(16)
        layout.addLayout(row,1)
        self.menu = QListWidget()
        self.menu.setAccessibleName("Accessibility categories")
        self.menu.setFixedWidth(225)
        self.menu.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.menu.setStyleSheet("QListWidget {border:0;padding:4px;} QListWidget::item {padding:12px 8px;border-radius:7px;} QListWidget::item:selected {background:#145b48;color:white;}")
        row.addWidget(self.menu)
        self.pages = QStackedWidget()
        row.addWidget(self.pages,1)
        self.menu.currentRowChanged.connect(self.navigate)

        self.page("Guided setup","What feels comfortable?",
                  "Choose what you can do today. Create a starter profile to keep your current bindings intact.")
        self.field("Hands","Hands to use")
        self.field("Contact","Comfortable contact")
        self.field("Reach","Comfortable movement range")
        self.field("Arm supported","My arm rests on a surface")
        self.field("Tremor","Reduce involuntary movement")
        self.fingers = {}
        group = QHBoxLayout()
        for name in Preferences.FINGERS:
            b = QCheckBox(name)
            b.setAccessibleName("Ignore "+name+" finger")
            self.fingers[name] = b
            group.addWidget(b)
        self.form.addRow("Ignore these fingers",group)
        self.info("One hand uses vertical swipes for scrolling. No pinch uses two fingers for clicking.")
        self.form.addRow(self.button("Create starter profile","setup",True))
        self.form.addRow(self.button("Go to calibration","calibrate"))

        self.page("Movement","Steadier pointing","Start low. Increase one setting at a time, then try it in Practice.")
        for k,label in (("Dead zone","Ignore jitter (pixels)"),("Left smoothing","Left smoothing (ms)"),
                        ("Right smoothing","Right smoothing (ms)"),("Contact tolerance","Extra contact tolerance (%)"),
                        ("Axis","Direction lock"),("Click guard","Stabilize clicks (ms)"),
                        ("Edge speed","Continue at edges (px/s)"),("Snap radius","Target assistance (px)"),
                        ("Sticky drag","Hold briefly to latch a drag"),("Magnifier","Show a magnified cursor area")):
            self.field(k,label)
        self.info("Zero uses the normal response. For sticky drag, hold for 0.45 seconds, release, then click again to drop. Target assistance uses nearby accessible controls. Magnification may need screen recording permission.")

        self.page("Display & audio","Make feedback easy to follow","Appearance changes can be tried before saving.")
        for k in ("Text scale","Large targets","High contrast","Color safe","Reduced motion","Simple view","Feedback","Chime"):
            self.field(k,{"Text scale":"Text size (%)","Color safe":"Blue and amber hand colors","Simple view":"Hide tracking details"}.get(k,k))
        self.info("Speech reads the action name. Tone plays the selected chime. Customize individual sounds in the Gesture library.")
        self.form.addRow(self.button("Try appearance and feedback","preview"))

        self.page("Safety","Stop and recover","Input pauses when editing. Camera recovery returns in preview. Desktop shortcuts require platform permissions.")
        self.field("Emergency key","Global F7 pauses input")
        self.field("Mouse override","Yield to physical mouse movement")
        self.field("Reconnect","Retry disconnected camera")
        self.field("Hold limit","Release after (seconds)")
        self.info("Escape pauses while the dashboard has focus. F7 and mouse override work with the desktop backend. Wayland users can assign a desktop shortcut to make pause.")
        self.startup = QCheckBox("Open dashboard at login • camera off")
        self.startup.setChecked(Startup.path().exists())
        self.form.addRow(self.startup)
        self.form.addRow(self.button("Apply login preference","startup"))
        self.form.addRow(self.button("Restore previous settings","restore"))

        self.page("Other inputs","Combine input methods","Choose one pointer source and add a switch, smile or local voice commands. Head and eye control are experimental. Start in Practice.")
        for key,name in (("Pointer source","Pointer source"),("Head gain","Head / eye sensitivity"),("Smile","Smile action"),
                         ("Switch","Switch or pedal key"),("Switch action","Switch action"),
                         ("Switch scanning","Scan dashboard controls"),("Scan interval","Scan interval (ms)"),
                         ("Voice","Microphone")):
            self.field(key,name)
        self.fields["Voice model"] = QLineEdit()
        self.fields["Voice model"].setAccessibleName("Local Vosk speech model folder")
        self.form.addRow("Local speech model",self.fields["Voice model"])
        choose = QPushButton("Choose speech model folder")
        choose.clicked.connect(self.choose_model)
        self.form.addRow(choose)
        self.info("Keyboard switches and pedals send the selected function key. Scan actions cycles through click, right click, drag and scroll. Speech listens for click, right click, drag, scroll up, scroll down, back, forward, undo or pause. Save before testing.")

        self.page("Practice","Try controls safely","Practice uses the current saved settings with a simulated cursor. No desktop input is sent. Return to Tracking to enable desktop control.")
        self.practice = Practice()
        self.form.addRow(self.practice)
        self.form.addRow(self.button("Start practice","practice",True))
        self.form.addRow(self.button("Stop practice","end"))
        self.form.addRow(self.button("Reset target","reset"))

        self.page("Learn a gesture","Teach a personal movement","Choose a hand and an action. Capture the same short movement three times, starting from a neutral pose. Only normalized landmark samples are saved to this profile.")
        self.train_side = QComboBox()
        self.train_side.addItems(["Right","Left"])
        self.train_action = ActionPicker(
            [name for name, event in Combinations.ACTIONS.items() if "shortcut" in event or "click" in event],
            "Learned action",
        )
        self.form.addRow("Hand",self.train_side)
        self.form.addRow("Action",self.train_action)
        self.training = self.label("Ready for example 1 of 3","muted")
        self.form.addRow(self.training)
        self.form.addRow(self.button("Capture example","capture",True))
        self.form.addRow(self.button("Clear examples","clear"))
        self.learned = QComboBox()
        self.form.addRow("Saved movements",self.learned)
        self.form.addRow(self.button("Practice selected movement","rehearse"))
        self.form.addRow(self.button("Remove selected movement","forget"))
        self.page("App rotation", "Rotate in selected apps", "Only the focused app can receive rotation. Zoom stays available everywhere. On Wayland, rotation stays off when focus is unavailable.")
        self.info("Choose a preset or type shortcuts like Ctrl+Left and Ctrl+Right. Alt means Option on Mac. Blender uses the numeric keypad with the pointer over the 3D view.")
        self.rotation = RotationEditor()
        self.form.addRow(self.rotation)
        self.message = self.label("Choose a category or start with guided setup.","muted")
        layout.addWidget(self.message)
        self.sections.currentChanged.connect(self.menu.setCurrentRow)
        self.menu.currentRowChanged.connect(self.sections.setCurrentIndex)
        self.menu.setCurrentRow(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        compact = self.width() < 850*max(1,self.fontMetrics().height()/17)
        self.menu.setVisible(not compact)
        self.sections.setVisible(compact)
        self.section_title.setVisible(not compact)

    def navigate(self, index):
        self.pages.setCurrentIndex(index)
        if index != 5:
            self.requested.emit("end")

    def choose_model(self):
        path = QFileDialog.getExistingDirectory(self,"Local speech model")
        if path:
            self.fields["Voice model"].setText(path)

    @staticmethod
    def label(text,kind):
        label = QLabel(text)
        label.setObjectName(kind)
        label.setWordWrap(True)
        return label

    def button(self,text,action,primary=False):
        b = QPushButton(text)
        if primary:
            b.setObjectName("primary")
        if action in ("setup","calibrate","practice","save","preview","reset","end"):
            Art.decorate(b, {"setup":"plus","calibrate":"target","practice":"play","save":"check",
                             "preview":"speaker","reset":"undo","end":"off"}[action], dark=primary)
        b.clicked.connect(lambda:self.requested.emit(action))
        return b

    def page(self,name,title,description):
        self.sections.addTab(Art.icon(name), name.replace("&","&&"))
        self.menu.addItem(name)
        self.menu.item(self.menu.count()-1).setIcon(Art.icon(name))
        self.menu.item(self.menu.count()-1).setToolTip(title)
        area = QScrollArea()
        area.setWidgetResizable(True)
        body = QFrame()
        body.setObjectName("panel")
        self.form = QFormLayout(body)
        self.form.setContentsMargins(25,20,25,20)
        self.form.setVerticalSpacing(13)
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.form.addRow(self.label(title,"heading"))
        self.info(description)
        area.setWidget(body)
        self.pages.addWidget(area)

    def info(self,text):
        detail = self.label(text,"muted")
        if len(text) > 125:
            toggle = QPushButton("Show tips")
            toggle.setCheckable(True)
            Art.decorate(toggle,"help",text)
            detail.hide()
            toggle.toggled.connect(detail.setVisible)
            toggle.toggled.connect(lambda on: toggle.setText("Hide tips" if on else "Show tips"))
            self.form.addRow(toggle)
        self.form.addRow(detail)

    def field(self,key,title):
        if key in Preferences.CHOICES:
            box = QComboBox()
            box.addItems(Preferences.CHOICES[key])
        elif key in Preferences.RANGES:
            box = QSpinBox()
            box.setRange(*Preferences.RANGES[key][:2])
        else:
            box = QCheckBox(title)
        box.setAccessibleName(title)
        self.fields[key] = box
        if key in ("Hands", "Contact", "Reach"):
            self.form.addRow(self.label(title, "subheading"))
            self.choice_rows[key] = ChoiceRow(box)
            self.form.addRow(self.choice_rows[key])
        elif isinstance(box,QCheckBox):
            self.form.addRow(box)
        else:
            self.form.addRow(title,box)

    def load(self,config,name):
        self.name.setText(name)
        self.rotation.load(config)
        p = Preferences.load(config)
        for key,b in self.fields.items():
            if isinstance(b,QCheckBox):
                b.setChecked(p[key])
            elif isinstance(b,QComboBox):
                b.setCurrentText(p[key])
            elif isinstance(b,QSpinBox):
                b.setValue(int(p[key]))
            else:
                b.setText(p[key])
        for name,b in self.fingers.items():
            b.setChecked(name in p["Ignored fingers"])
        self.train_side.setCurrentText(config.get("Cursor hand","Right"))
        self.learned.clear()
        self.learned.addItems([r["Hand"]+" · "+r["Action"] for r in config.get("Trained gestures",[])])

    def value(self):
        p = {}
        for key,b in self.fields.items():
            p[key] = (b.isChecked() if isinstance(b,QCheckBox) else b.currentText() if isinstance(b,QComboBox)
                      else b.value() if isinstance(b,QSpinBox) else b.text().strip())
        p["Ignored fingers"] = [k for k,b in self.fingers.items() if b.isChecked()]
        return p
