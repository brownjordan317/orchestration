from copy import deepcopy
from time import monotonic

from ...accessibility.audio import GestureAudio
from ...gestures.finger_sets import FingerSets
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QFormLayout, QFrame,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)
from ...gestures.combinations import Combinations
from ..controls.choices import VisualChoice
from ..controls.art import Art
from ..controls.split import AdaptiveSplit
from .draft import RuleDraft
from .advanced import Advanced
from .modifiers import ModifierPicker
from ...actions.modifiers import ClickModifiers
from .pose_picker import PosePicker
from .pinch_pairs import PinchPairs
from .finger_modifiers import FingerModifierPanel
from ...gestures.modifier_families import ModifierFamilies
from ...modes.mouse.bindings import Bindings
from ..action_picker import ActionPicker
from ..settings import Settings
from .animation import GestureClip
from .catalog import Catalog


class GestureBuilder(QWidget):
    """Edit a private copy until the dashboard saves the selected profile."""

    saved = Signal(dict)
    staged = Signal(dict)
    practice = Signal(dict, dict)
    sound_preview = Signal(str, str)

    def __init__(self, parent, config, mode, profile="Default"):
        super().__init__(parent)
        self.baseline = deepcopy(config)
        self.profile = profile
        self.mode = mode
        self.settings = Settings()
        self.settings.setParent(self)
        self.settings.hide()
        self.settings.load(config)
        self.access = config.get("Accessibility",{})
        self.model = RuleDraft(self.settings, mode)
        self.rules = self.model.rules(config)
        self.editing = self.source = None
        self.loading = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(12)
        head = QHBoxLayout()
        root.addLayout(head)
        self.profile_name = self.label(profile or "New profile", "heading")
        self.mode_label = self.label(mode.capitalize(), "status")
        head.addWidget(self.profile_name)
        head.addWidget(self.mode_label)
        head.addStretch()
        self.finger_panel = FingerModifierPanel(config)
        self.finger_panel.hide()
        self.finger_panel.changed.connect(self.set_finger_modifiers)
        self.finger_panel.learn.connect(self.learn_pair)
        self.finger_toggle = QPushButton("Finger modifiers")
        Art.decorate(self.finger_toggle, "keys", "Assign Shift or Control to a pinch and try it with the camera.")
        self.finger_toggle.setCheckable(True)
        self.finger_toggle.toggled.connect(self.show_modifiers)
        self.finger_toggle.setVisible(mode == "mouse")
        head.addWidget(self.finger_toggle)
        self.pause = self.button("Pause animations", self.toggle)
        self.pause.setToolTip("Freeze the demonstrations at the current pose.")
        head.addWidget(self.pause)
        self.add_gesture = self.button("New gesture", self.new, True)
        Art.decorate(self.add_gesture,"plus","Build a gesture from hand shapes and movement.",18,True)
        head.addWidget(self.add_gesture)
        self.split = AdaptiveSplit(("Gesture library","Editing"), (6,5), 925)
        root.addWidget(self.split,1)
        gallery = self.split.column(0)
        details = self.split.column(1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search actions, poses or movements")
        self.search.setAccessibleName("Find a gesture")
        self.search.addAction(Art.icon("search"), QLineEdit.LeadingPosition)
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        self.modifier_scroll = QScrollArea()
        self.modifier_scroll.setWidgetResizable(True)
        self.modifier_scroll.setWidget(self.finger_panel)
        self.finger_panel.show()
        self.modifier_scroll.hide()
        gallery.addWidget(self.modifier_scroll, 1)
        gallery.addWidget(self.search)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.columns = 2
        gallery.addWidget(self.scroll)
        panel = QFrame()
        panel.setObjectName("panel")
        panel.setMinimumWidth(320)
        self.editor = QScrollArea()
        self.editor.setWidgetResizable(True)
        self.editor.setWidget(panel)
        details.addWidget(self.editor)
        self.demo_scroll = QScrollArea()
        self.demo_scroll.setWidgetResizable(True)
        self.demo_scroll.setWidget(self.finger_panel.demo)
        self.demo_scroll.hide()
        details.addWidget(self.demo_scroll)
        col = QVBoxLayout(panel)
        col.setContentsMargins(17, 15, 17, 15)
        col.setSpacing(10)
        self.title = self.label("", "heading")
        col.addWidget(self.title)
        self.preview = GestureClip({}, True)
        self.preview.setFixedHeight(132)
        self.preview.setAccessibleName("Gesture demonstration")
        col.addWidget(self.preview)
        self.description = self.label("", "muted")
        col.addWidget(self.description)
        self.add_pair = self.button("+ Add a modified click", self.new_pair)
        col.addWidget(self.add_pair)
        self.form = QFormLayout()
        self.form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        col.addLayout(self.form)
        self.boxes = {}
        choices = [name for name, event in Combinations.ACTIONS.items() if mode == "mouse" or "shortcut" in event]
        for side in ("Left", "Right"):
            picker = PosePicker(side, self.access)
            self.boxes[side] = picker
            self.form.addRow(side + " hand", picker)
            picker.changed.connect(self.changed)
            picker.solo.connect(self.use_one_hand)
        motion = VisualChoice()
        for option in Combinations.MOTIONS:
            motion.addItem(option, option)
        motion.setAccessibleName("Motion")
        self.boxes["Motion"] = motion
        self.form.addRow("Motion", motion)
        motion.currentTextChanged.connect(self.changed)
        action = ActionPicker(choices)
        self.boxes["Action"] = action
        self.form.addRow("Action", action)
        action.changed.connect(self.changed)
        self.threshold = QDoubleSpinBox()
        self.threshold.setAccessibleName("Gesture threshold")
        self.form.insertRow(3, "Threshold", self.threshold)
        self.threshold.valueChanged.connect(self.changed)
        self.modifiers = ModifierPicker(self.changed)
        self.form.addRow("Hold keys", self.modifiers)
        self.audio_row = QHBoxLayout()
        self.chime = QComboBox()
        self.chime.setAccessibleName("Gesture chime")
        self.chime.addItems(GestureAudio.OPTIONS)
        self.chime.currentTextChanged.connect(self.changed)
        self.audio_row.addWidget(self.chime, 1)
        self.listen = self.button("Listen", self.preview_sound)
        self.audio_row.addWidget(self.listen)
        self.form.addRow("Chime", self.audio_row)
        self.options = self.button("Advanced options", self.expand)
        self.options.setCheckable(True)
        col.addWidget(self.options)
        self.advanced = Advanced(self.changed, self.access)
        col.addWidget(self.advanced)
        self.hint = self.label("", "muted")
        col.addWidget(self.hint)
        col.addStretch()
        buttons = QHBoxLayout()
        col.addLayout(buttons)
        buttons.addStretch()
        self.commit = self.button("Add gesture", self.store, True)
        buttons.addWidget(self.commit)
        footer = QHBoxLayout()
        root.addLayout(footer)
        self.message = self.label("Input paused while editing.", "muted")
        footer.addWidget(self.message, 1)
        self.undo = self.button("Undo delete", self.undo_delete)
        self.undo.hide()
        footer.addWidget(self.undo)
        footer.addWidget(self.button("Discard changes", self.discard))
        self.save = self.button("Save bindings", self.finish, True)
        footer.addWidget(self.save)
        self.message.setToolTip("Save to apply staged changes to this profile.")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.animate)
        self.timer.start(50)
        self.refresh()
        if self.entries:
            self.select(0)
        else:
            self.new()

    @staticmethod
    def label(text, name):
        label = QLabel(text)
        label.setObjectName(name)
        label.setWordWrap(True)
        return label

    @staticmethod
    def button(text, handler, primary=False):
        b = QPushButton(text)
        b.setAutoDefault(False)
        if primary:
            b.setObjectName("primary")
        if text in Art.NAMES:
            Art.decorate(b, text, size=18, dark=primary)
        b.clicked.connect(handler)
        return b

    def show_modifiers(self, enabled):
        for widget in (self.scroll, self.search, self.editor, self.add_gesture):
            widget.setVisible(not enabled)
        self.modifier_scroll.setVisible(enabled)
        self.demo_scroll.setVisible(enabled)
        self.finger_toggle.setText("Back to gestures" if enabled else "Finger modifiers")
        Art.decorate(self.finger_toggle, "left" if enabled else "keys",
                     "Return to the gesture library." if enabled else "Choose how to hold keys while clicking.")
        self.split.tabs.setTabText(0, "Modifiers" if enabled else "Gesture library")
        self.split.tabs.setTabText(1, "Preview" if enabled else "Editing")
        self.split.tabs.setCurrentIndex(0)
        self.compact_labels()
        self.finger_panel.animate(self.preview.phase)
        self.changed()
        if enabled:
            self.save.setEnabled(True)
            self.message.setText("Save applies modifiers and staged edits.")
        else:
            self.message.setText("Input paused while editing.")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self,"cards"):
            return
        wide = self.width() > 815 * max(1,self.fontMetrics().height()/17)
        self.profile_name.setVisible(wide)
        self.mode_label.setVisible(wide)
        self.compact_labels()
        self.columns = 1 if self.width() < 545 or self.fontMetrics().height()>21 else 2
        self.filter(self.search.text())

    def compact_labels(self):
        short = self.width() < 620*max(1,self.fontMetrics().height()/17)
        paused = self.preview.phase is not None
        self.pause.setText(("Play" if paused else "Pause") + ("" if short else " animations"))
        self.add_gesture.setText("New" if short else "New gesture")
        self.finger_toggle.setText(("Back" if short else "Back to gestures") if self.finger_toggle.isChecked()
                                  else ("Modifiers" if short else "Finger modifiers"))
        self.pause.setAccessibleName("Play animations" if paused else "Pause animations")
        self.finger_toggle.setAccessibleName("Back to gestures" if self.finger_toggle.isChecked() else "Finger modifiers")

    def animate(self):
        self.finger_panel.animate(self.preview.phase)
        self.preview.update()
        for _, clip, _ in self.cards:
            if not clip.visibleRegion().isEmpty():
                clip.update()

    def toggle(self):
        phase = monotonic()%3/3 if self.timer.isActive() else None
        for clip in [self.preview, self.finger_panel.demo.clip, *(clip for _, clip, _ in self.cards)]:
            clip.phase = phase
        if self.timer.isActive():
            self.timer.stop()
            self.finger_panel.animate(phase)
            self.pause.setText("Play animations")
            Art.decorate(self.pause,"play","Resume gesture demonstrations.")
        else:
            self.timer.start()
            self.pause.setText("Pause animations")
            Art.decorate(self.pause,"pause","Freeze the demonstrations at the current pose.")

        self.compact_labels()

    @staticmethod
    def summary(r):
        return "  +  ".join(side[0]+" · "+FingerSets.label(r[side]) for side in ("Left","Right") if r[side])

    def keys_for(self, recipe):
        if recipe["Action"] not in ClickModifiers.ACTIONS:
            return []
        return self.settings.original.get("Click modifiers", {}).get(ClickModifiers.key(recipe), [])

    def selected_keys(self):
        return self.modifiers.value() if self.boxes["Action"].currentText() in ClickModifiers.ACTIONS else []

    def refresh(self):
        self.entries = list(self.rules)
        self.entries.extend(Catalog.entries(self.settings, self.mode))
        host = QWidget()
        self.grid = QGridLayout(host)
        self.grid.setContentsMargins(0, 0, 6, 0)
        self.grid.setAlignment(Qt.AlignTop)
        self.cards = []
        self.crosses = []
        self.practices = []
        for i, r in enumerate(self.entries):
            action_label = ModifierPicker.label(r["Action"], self.keys_for(r))
            card = QPushButton(host)
            card.setAutoDefault(False)
            card.setCheckable(True)
            card.setAccessibleName(action_label+" · "+self.summary(r)+" · "+r["Motion"])
            card.setMinimumHeight(218)
            card.setToolTip("Edit " + action_label + " · " + self.summary(r))
            card.setObjectName("gestureCard")
            card.setStyleSheet("QPushButton#gestureCard {min-height:216px;padding:0; background:white;border-radius:12px;}"
                               "QPushButton#gestureCard:hover {border:1px solid #459277;}"
                               "QPushButton#gestureCard:focus {border:3px solid #b25b00;} QPushButton#gestureCard:checked {background:#e5f3e9;border:2px solid #177052;}")
            if self.settings.original.get("Accessibility",{}).get("High contrast"):
                card.setStyleSheet("QPushButton#gestureCard {min-height:216px;padding:0;background:#203955;border:1px solid white;border-radius:12px;} QPushButton#gestureCard:checked {border:3px solid #ffe783;} QLabel {background:transparent;color:white;}")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(9, 9, 9, 8)
            layout.setSpacing(3)
            clip = GestureClip(r)
            clip.phase = self.preview.phase
            title = self.label(("◆  " if "Source" not in r else "")+action_label, "")
            title.setStyleSheet("font-weight:600;")
            poses = self.label(self.summary(r), "muted")
            poses.setAccessibleName(self.summary(r))
            clip.setAttribute(Qt.WA_TransparentForMouseEvents)
            top = QGridLayout()
            top.setContentsMargins(0, 0, 0, 0)
            top.addWidget(clip, 0, 0)
            cross = self.button("×", lambda checked=False, index=i: self.delete_card(index))
            cross.setAccessibleName("Delete "+r["Action"])
            cross.setCursor(Qt.PointingHandCursor)
            cross.setStyleSheet("""
                QPushButton {min-height:32px;min-width:32px;
                    padding:0;margin:4px;border-radius:12px;background:#fff2f0;
                    color:#98262b;font-size:19px;font-weight:600;border:none;}
                QPushButton:hover {background:#bf343a;color:white;}
                QPushButton:disabled {background:#334d4a;color:#8da29b;}
            """)
            source = r.get("Source")
            disabled = r["Action"] == "Disabled"
            cross.setEnabled(not disabled)
            shared = [e["Action"] for e in self.entries if source is not None and e.get("Source") is source]
            cross.setToolTip("Already disabled" if disabled else
                             "Delete " + (", ".join(shared) if shared else r["Action"]))
            self.crosses.append(cross)
            top.addWidget(cross, 0, 0, Qt.AlignRight | Qt.AlignTop)
            practice = self.button("Practice", lambda checked=False, index=i: self.rehearse(index))
            practice.setAccessibleName("Practice " + r["Action"] + " · " + self.summary(r) + " · " + r["Motion"])
            practice.setEnabled(not disabled)
            practice.setToolTip("Rehearse without moving the real pointer.")
            practice.setStyleSheet("QPushButton {padding:4px 8px;}")
            self.practices.append(practice)
            layout.addLayout(top)
            heading = QHBoxLayout()
            title.setAttribute(Qt.WA_TransparentForMouseEvents)
            heading.addWidget(title, 1)
            heading.addWidget(practice)
            layout.addLayout(heading)
            for widget in (poses, self.label(r["Motion"], "muted")):
                widget.setAttribute(Qt.WA_TransparentForMouseEvents)
                layout.addWidget(widget)
            card.clicked.connect(lambda checked=False, index=i: self.edit_card(index))
            terms = " ".join(side+" "+r[side] for side in ("Left", "Right") if r[side])
            self.cards.append((card, clip, (terms+" "+self.summary(r)+" "+r["Motion"]+" "+action_label).lower()))
        if not self.entries:
            self.entries.append(Catalog.recipe("", "", "", "No active gestures"))
        self.empty = self.label("No matching gestures. Try a finger name or action." if self.cards else
                                "No gestures enabled. Add a gesture or restore one in Tracking → Bindings.", "muted")
        self.grid.addWidget(self.empty, 0, 0, 1, 2)
        self.scroll.setWidget(host)
        self.filter(self.search.text())

    def filter(self, text):
        n = 0
        for card, _, terms in self.cards:
            show = all(word in terms for word in text.lower().split())
            card.setVisible(show)
            if show:
                self.grid.addWidget(card, n//self.columns, n%self.columns)
                n += 1
        self.empty.setVisible(n == 0)

    def expand(self, on):
        self.advanced.setVisible(on)
        self.options.setText("Hide advanced options" if on else "Advanced options")
        if on:
            QTimer.singleShot(0, lambda:self.editor.ensureWidgetVisible(self.advanced))

    def learn_pair(self, key):
        self.practice.emit(self.settings.value(), {"Action":"Learn " + ModifierFamilies.LABELS[key],
                                                  "Learn modifier":key})

    def set_finger_modifiers(self, changes):
        config = self.settings.value() | changes
        try:
            Bindings.load(config)
        except ValueError as error:
            self.finger_panel.load(self.settings.original)
            self.message.setText(str(error))
            return
        self.settings.original.update(changes)
        self.finger_panel.load(config)
        self.staged.emit(config)
        self.changed()
        self.message.setText("Modifier settings staged. Save bindings to apply.")

    def new_pair(self):
        self.select(None, self.pair_suggestion | {"Action": self.entry["Action"]})
        self.modifiers.boxes["shift"].setChecked(True)

    def select(self, index, suggestion=None):
        self.editing = index
        for i, (card, _, _) in enumerate(self.cards):
            card.setChecked(i == index)
        self.entry = self.entries[index] if index is not None else {
            "Left":"Ring pinch", "Right":"Ring pinch", "Motion":"Pull apart",
            "Threshold":.8, "Action":"Play pause"}
        self.add_pair.hide()
        if index is None:
            if self.mode == "mouse":
                self.entry = suggestion or PinchPairs.suggest(self.entries, self.settings.original) or self.entry
            hand = self.access.get("Hands","Both")
            no_pinch = self.access.get("Contact")=="No pinch"
            if hand != "Both" or no_pinch:
                side = hand if hand!="Both" else self.settings.side.currentText()
                tips = tuple(i for i, name in FingerSets.NAMES.items()
                             if i != 4 and name not in self.access.get("Ignored fingers", []))
                self.entry[side] = FingerSets.POSES.get(tips[:2], "Thumb only")
                self.entry["Left" if side=="Right" else "Right"] = ""
                self.entry["Motion"] = "Swipe up"
        self.source = self.entry.get("Source")
        self.blank = index is not None and not self.cards
        self.loading = True
        self.options.setChecked(False)
        self.expand(False)
        self.options.setVisible(not self.blank)
        self.form.setRowVisible(self.modifiers, False)
        self.form.setRowVisible(self.audio_row, not self.blank)
        self.advanced.load(self.entry)
        self.editor.verticalScrollBar().setValue(0)
        self.title.setText("New gesture" if index is None else self.entry["Action"])
        self.preview.setVisible(not self.blank)
        self.commit.setVisible(not self.blank)
        self.commit.setText("Add gesture" if index is None else "Update gesture")
        for box in self.boxes.values():
            self.form.setRowVisible(box, not self.blank)
        if self.blank:
            self.form.setRowVisible(self.threshold, False)
            self.description.clear()
            self.hint.setText("Choose + New gesture to start building.")
            self.commit.setEnabled(False)
            self.save.setEnabled(True)
            self.loading = False
            return
        r = self.model.normalize(self.entry)
        for key, box in self.boxes.items():
            if isinstance(box, (PosePicker, ActionPicker)):
                box.load(r[key])
                continue
            box.setCurrentIndex(box.findData(r[key]))
        self.units()
        self.threshold.setValue(r["Threshold"])
        self.original_keys = self.keys_for(self.entry)
        self.modifiers.load(self.original_keys)
        self.original_sound = self.settings.original.get("Gesture chimes", {}).get(
            GestureAudio.key(self.mode, self.entry), "Profile default")
        self.chime.setCurrentText(self.original_sound)
        self.loading = False
        self.initial = self.draft()
        self.changed()

    def edit_card(self, index):
        self.select(index)
        self.split.tabs.setCurrentIndex(1)
        self.editor.verticalScrollBar().setValue(0)

    def new(self):
        self.edit_card(None)

    def use_one_hand(self, side):
        other = "Left" if side == "Right" else "Right"
        self.boxes[other].load("")
        motion = self.boxes["Motion"]
        if motion.currentText() not in Combinations.SWIPES:
            motion.setCurrentText("No movement")
        picker = self.boxes[side]
        picker.add.setChecked(False)
        picker.render()
        self.changed()
        self.boxes["Action"].setFocus()

    def units(self):
        motion = self.boxes["Motion"].currentText()
        turn = motion.startswith("Turn")
        self.form.setRowVisible(self.threshold, motion != "No movement")
        self.threshold.setDecimals(0 if turn else 2)
        self.threshold.setRange(10 if turn else .25, 120 if turn else 3)
        self.threshold.setSingleStep(5 if turn else .05)
        self.threshold.setSuffix("°" if turn else " palms")
        self.threshold.setValue(25 if turn else 1.25 if motion.startswith("Swipe") else .8)

    def draft(self):
        return {k: box.currentData() for k, box in self.boxes.items()} | {"Threshold":self.threshold.value()} | self.advanced.value()

    def preview_sound(self):
        self.sound_preview.emit(self.boxes["Action"].currentText(), self.chime.currentText())

    def changed(self, *_):
        if self.loading or self.blank:
            return
        if self.sender() is self.boxes["Motion"]:
            self.loading = True
            self.units()
            self.loading = False
        draft = self.draft()
        binding_changed = draft != self.initial or self.editing is None
        self.form.setRowVisible(self.modifiers, draft["Action"] in ClickModifiers.ACTIONS)
        dirty = (binding_changed or self.chime.currentText() != self.original_sound
                 or self.selected_keys() != self.original_keys)
        self.listen.setEnabled(self.chime.currentText() != "Silent")
        self.commit.setEnabled(dirty)
        self.preview.recipe = dict(draft)
        if draft["Motion"] == "No movement" and draft["Action"] in ("Move pointer", "Drag", "Reposition"):
            self.preview.recipe["Motion"] = "Lift" if draft["Action"] == "Reposition" else "Move pointer"
        self.preview.update()
        single_click = (self.mode == "mouse" and self.editing is not None and not dirty
                        and draft["Left"] in Combinations.PINCHES and not draft["Right"]
                        and draft["Motion"] == "No movement" and draft["Action"].endswith(" click"))
        self.pair_suggestion = PinchPairs.suggest(self.entries, self.settings.original, draft["Left"]) if single_click else None
        self.add_pair.setVisible(bool(self.pair_suggestion))
        result = ModifierPicker.label(draft["Action"], self.selected_keys())
        if draft["Motion"] == "No movement":
            poses = " + ".join(side + " " + FingerSets.label(draft[side]).lower()
                               for side in ("Left", "Right") if draft[side])
            self.description.setText(poses + "  →  " + result)
        else:
            self.description.setText(self.summary(draft)+"\n"+draft["Motion"]+"  →  "+result)
        self.preview.setAccessibleDescription(self.description.text())
        motion = draft["Motion"]
        note = ("Compare pinch points or extended fingertips." if motion.startswith("Right") else
                "Rotate the line between hands." if motion.startswith("Turn") else
                "Swipe with the cursor hand, or the selected hand if using only one." if motion.startswith("Swipe") else
                "Choose a pose for either hand or both. Not used leaves that hand free." if motion == "No movement" else
                "Change the distance between pinch points or extended fingertips.")
        if motion == "No movement" and all(draft[s] in Combinations.PINCHES for s in ("Left", "Right")):
            note = "Pinch with the right hand first, then add the left. Release both to reset."
            if draft["Action"] in ("Left click", "Middle click") and draft.get("Activation", "Automatic") in ("Automatic", "Hold"):
                note = "Pinch right first. Hold both to drag. Release the left pinch to finish or switch buttons."
        if draft["Action"] in ClickModifiers.HOLDS:
            side = self.settings.side.currentText()
            steer = "move the pinch" if draft[side] in Combinations.PINCHES else "point as usual"
            note = f"Keep the pose and {steer} with your {side.lower()} hand. Release the pose to let go of the key."
        if draft["Action"] in ("Rotate left", "Rotate right"):
            note = "Configure supported apps and shortcuts in Accessibility → App rotation."
        if binding_changed and self.source is not None:
            shared = [r["Action"] for r in self.entries if r.get("Source") is self.source and r is not self.entry]
            if shared and self.source.currentText() not in ("Scroll", "Zoom and rotate"):
                note += " Replacing this binding also removes " + ", ".join(shared) + "."
        if binding_changed:
            try:
                self.model.build(self.entry, self.editing, draft)
            except ValueError as error:
                note = str(error)
                self.commit.setEnabled(False)
        self.hint.setText(note)
        self.save.setEnabled(self.finger_toggle.isChecked() or not dirty or self.commit.isEnabled())

    def store(self):
        if not self.commit.isEnabled():
            return False
        try:
            draft = self.draft()
            if self.editing is not None and draft == self.initial:
                config, index = self.settings.value(), self.editing
                target = self.entry
            else:
                config, index = self.model.build(self.entry, self.editing, draft)
                native = self.source is not None and self.source.findText(
                    self.model.native_value(self.source, self.initial, draft) or "") >= 0
                target = (draft | {"Source":self.source, "Motion":self.entry["Motion"]}) if native else draft
            ClickModifiers.save(config, self.entry if self.editing is not None else None,
                                target, self.selected_keys())
            sounds = config.get("Gesture chimes", {})
            if self.editing is not None:
                sounds.pop(GestureAudio.key(self.mode, self.entry), None)
            if self.chime.currentText() != "Profile default":
                sounds[GestureAudio.key(self.mode, target)] = self.chime.currentText()
            if sounds:
                config["Gesture chimes"] = sounds
            else:
                config.pop("Gesture chimes", None)
        except ValueError as error:
            self.message.setText(str(error))
            return False
        self.install(config, index)
        self.message.setText("Updated in the library. Save bindings to apply your changes.")
        return True

    def install(self, config, index):
        self.undo.hide()
        self.rules = self.model.rules(config)
        self.settings.load(config)
        self.finger_panel.load(config)
        self.search.clear()
        self.refresh()
        self.select(min(index, len(self.entries)-1))
        if self.cards:
            self.scroll.ensureWidgetVisible(self.cards[self.editing][0])
        self.staged.emit(self.settings.value())

    def rehearse(self, index):
        self.practice.emit(self.settings.value(), self.entries[index])

    def delete_card(self, index):
        if not self.crosses[index].isEnabled():
            return
        snapshot = self.settings.value(), index
        entry = self.entries[index]
        source = entry.get("Source")
        shared = [r["Action"] for r in self.entries if source is not None and r.get("Source") is source]
        config, _ = self.model.build(entry, index, None, delete=True)
        sounds = config.get("Gesture chimes", {})
        for other in self.entries:
            if other is entry or (source is not None and other.get("Source") is source):
                sounds.pop(GestureAudio.key(self.mode, other), None)
        if not sounds:
            config.pop("Gesture chimes", None)
        ClickModifiers.save(config, entry, None, [])
        self.install(config, index)
        self.deleted = snapshot
        self.undo.show()
        self.message.setText("Deleted "+(", ".join(shared) or entry["Action"])+". Save bindings to apply.")

    def undo_delete(self):
        self.install(*self.deleted)
        self.message.setText("Deletion undone.")

    def discard(self):
        self.install(self.baseline, 0)
        self.message.setText("Library changes discarded.")

    def hideEvent(self, event):
        self.timer.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        if self.preview.phase is None:
            self.timer.start()
        super().showEvent(event)

    def finish(self):
        if not self.save.isEnabled():
            return
        if not self.finger_toggle.isChecked() and self.commit.isEnabled() and not self.store():
            return
        self.result_config = self.settings.value()
        self.saved.emit(self.result_config)
