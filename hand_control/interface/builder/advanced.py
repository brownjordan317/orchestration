from PySide6.QtWidgets import QWidget, QComboBox, QSpinBox, QFormLayout
from .pose_picker import PosePicker
from ...gestures.behavior import Behavior


class Advanced(QWidget):
    def __init__(self, changed, access):
        super().__init__()
        form = QFormLayout(self)
        form.setContentsMargins(0,6,0,8)
        self.fields = {}
        for key, items in Behavior.OPTIONS.items():
            if key == "First pose":
                picker = PosePicker(key, access)
                picker.changed.connect(changed)
                form.addRow(key, picker)
                self.fields[key] = picker
                continue
            box = QComboBox()
            for item in items:
                box.addItem(item, item)
            box.currentTextChanged.connect(changed)
            form.addRow(key,box)
            self.fields[key] = box
        for key,(low,high,default) in Behavior.RANGES.items():
            spin = QSpinBox()
            spin.setRange(low, high)
            spin.setValue(default)
            if key == "Grace ms":
                spin.setSpecialValueText("Profile")
            spin.valueChanged.connect(changed)
            form.addRow(key,spin)
            self.fields[key] = spin
        for name,widget in self.fields.items():
            widget.setAccessibleName(name)
        self.hide()

    def load(self, rule):
        for key,box in self.fields.items():
            if isinstance(box, PosePicker):
                box.load(rule.get(key, "None"))
            elif key in Behavior.OPTIONS:
                box.setCurrentIndex(box.findData(rule.get(key,Behavior.OPTIONS[key][0])))
            else:
                box.setValue(int(rule.get(key,Behavior.RANGES[key][2])))

    def value(self):
        values = {}
        for key,box in self.fields.items():
            if key in Behavior.OPTIONS:
                v,default = box.currentData(),Behavior.OPTIONS[key][0]
            else:
                v,default = box.value(),Behavior.RANGES[key][2]
            if v != default:
                values[key] = v
        return values
