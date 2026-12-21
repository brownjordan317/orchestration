class Theme:
    STYLE = """
    QWidget {background:#f3f5f1;color:#17342d;font-family:"Helvetica Neue","Arial";font-size:14px;}
    QLabel {background:transparent;}
    QLabel#brand {font-size:26px;font-weight:700;letter-spacing:-1px;}
    QLabel#heading {font-size:18px;font-weight:600;}
    QLabel#muted {color:#567067;font-size:13px;}
    QLabel#number {font-size:20px;font-weight:600;}
    QLabel#status {background:#e1ebdf;border-radius:12px;padding:6px 14px;font-size:12px;font-weight:600;}
    QFrame#panel {background:white;border:1px solid #dbe4de;border-radius:14px;}
    QFrame#panel QLabel {background:transparent;}
    QPushButton,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit {border:1px solid #cfdad3;border-radius:7px;background:#fff;min-height:22px;padding:6px 11px;}
    QPushButton {font-weight:500;}
    QPushButton:hover {background:#e6efe6;}
    QPushButton:disabled {color:#84988d;background:#e6ebe6;}
    QPushButton#primary {color:white;background:#13634d;border-color:#13634d;font-weight:600;}
    QPushButton#primary:hover {background:#0b4b3a;}
    QPushButton#primary:disabled {background:#9ab6ac;border-color:#9ab6ac;}
    QPushButton:checked {background:#d9eddf;color:#16573f;}
    QComboBox QAbstractItemView {background:white;selection-background-color:#146149;selection-color:white;}
    QTabWidget::pane {border:1px solid #dbe4de;border-radius:10px;background:white;}
    QTabBar::tab {padding:10px 14px;border-bottom:2px solid transparent;color:#557369;}
    QTabBar::tab:selected {border-color:#19664c;color:#134c39;font-weight:600;}
    QScrollArea {border:0;}
    QSlider::groove:horizontal {height:5px;background:#d6e2d9;border-radius:2px;}
    QSlider::sub-page:horizontal {background:#298662;border-radius:2px;}
    QSlider::handle:horizontal {background:#175f49;width:14px;margin:-5px 0;border-radius:7px;}
    QProgressBar {border:0;background:#d9e4db;max-height:6px;border-radius:3px;}
    QProgressBar::chunk {background:#178760;border-radius:3px;}
    QCheckBox {spacing:7px;}
    QLabel#subheading {font-weight:600;color:#234e46;}
    QFrame#tileMenu {background:#f4f7f5;border:1px solid #95b4aa;border-radius:12px;}
    QFrame#tileMenu QPushButton {text-align:left;padding:6px 10px;border-radius:10px;}
    QPushButton:checked {border:2px solid #13735a;background:#d5efe3;}
    QTabBar::tab:hover {background:#e2eee7;}
    QComboBox:hover, QLineEdit:hover {border-color:#377963;}
    QPushButton:focus, QComboBox:focus, QCheckBox:focus, QSlider:focus, QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {border:2px solid #ad5a00;}
    QToolTip {background:white;color:#133a31;padding:5px;}
    """
