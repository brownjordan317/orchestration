from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget, QLabel, QPushButton, QHBoxLayout, QVBoxLayout

from .animation import GestureClip
from .modifiers import ModifierPicker
from ...actions.modifiers import ClickModifiers
from ..visuals import Skeleton
from ...core.gesture_practice import GesturePractice
from ...core.modifier_practice import ModifierPractice
from ...gestures.finger_sets import FingerSets
from ...gestures.combinations import Combinations


class PracticePanel(QWidget):
    """A focused rehearsal with a live mirror and no desktop output."""

    finished = Signal()
    fitted = Signal(dict)

    def __init__(self):
        super().__init__()
        self.session = None
        layout = QVBoxLayout(self)
        header = QHBoxLayout()
        layout.addLayout(header)
        self.title = QLabel()
        self.title.setObjectName("heading")
        header.addWidget(self.title, 1)
        self.back = QPushButton("Done")
        self.back.clicked.connect(self.finished.emit)
        header.addWidget(self.back)
        body = QHBoxLayout()
        layout.addLayout(body, 1)
        self.mirror = Skeleton()
        body.addWidget(self.mirror, 3)
        guide = QVBoxLayout()
        body.addLayout(guide, 2)
        self.demo = GestureClip({}, True)
        guide.addWidget(self.demo)
        self.steps = QLabel()
        self.steps.setWordWrap(True)
        guide.addWidget(self.steps)
        self.result = QLabel()
        self.result.setObjectName("status")
        self.result.setWordWrap(True)
        guide.addWidget(self.result)
        self.retry = QPushButton("Try again")
        self.retry.clicked.connect(self.reset)
        guide.addWidget(self.retry)
        self.use_pair = QPushButton("Use this right pinch")
        self.use_pair.clicked.connect(self.accept_pair)
        guide.addWidget(self.use_pair)
        guide.addStretch()
        layout.addWidget(QLabel("Practice only  ·  Desktop input is paused. Press Escape to finish."))

    def begin(self, mode, config, recipe, learned, phase):
        self.args = mode, config, recipe, learned
        self.fitting = "Learn modifier" in recipe
        if self.fitting:
            self.title.setText(recipe["Action"])
            self.demo.hide()
            self.demo.recipe = {}
            self.steps.setText("Open both hands. Choose a comfortable right pinch and a left click. "
                               "Hold them together for a moment. Try ring or pinky on the right.")
            self.reset()
            return
        keys = [] if learned is not None else config.get("Click modifiers", {}).get(ClickModifiers.key(recipe), [])
        self.title.setText("Practice  ·  " + ModifierPicker.label(recipe["Action"], keys))
        self.demo.setVisible(learned is None)
        self.demo.phase = phase
        self.demo.recipe = recipe if learned is None else {}
        if learned is not None:
            lines = [f"Repeat the movement you taught with your {recipe['Hand'].lower()} hand."]
        else:
            lines = []
            if recipe.get("First pose", "None") != "None":
                lines.append("Start with " + FingerSets.label(recipe["First pose"]))
            for side in ("Left", "Right"):
                if recipe[side]:
                    lines.append(side + " hand  ·  " + FingerSets.label(recipe[side]))
            motion = recipe["Motion"]
            if motion == "Pinch":
                if recipe["Action"] == "Middle click":
                    lines.append("Tap to click. Hold the pinch and move your pointing hand to drag.")
                else:
                    lines.append("Start separated, then pinch and release.")
            elif motion == "No movement":
                lines.append("Hold the pose" + (" and move." if recipe["Action"] in ("Move pointer", "Drag") else "."))
            else:
                lines.append(motion)
            if recipe.get("Hold ms"):
                lines.append(f"Hold for {recipe['Hold ms']/1000:g} seconds.")
        self.steps.setText("\n\n".join(lines))
        self.reset()

    def accept_pair(self):
        if self.fitting and self.session and self.session.success:
            self.fitted.emit(self.session.mapping)
            self.finished.emit()

    def reset(self):
        self.use_pair.hide()
        self.session = (ModifierPractice if self.fitting else GesturePractice)(*self.args)
        self.result.setText("Ready · Show your hands to the camera.")
        self.mirror.show_frame(None, {}, "Waiting for camera")

    def tick(self, frame, detections, now):
        session = self.session
        hands, event = session.process(detections, now)
        self.mirror.show_frame(frame, hands, event.get("feedback", "") or "")
        if self.fitting:
            self.result.setText(session.message)
            self.use_pair.setVisible(session.success)
            return
        if self.demo.phase is None:
            self.demo.update()
        if session.success:
            self.result.setText("✓ Recognized · " + session.recipe["Action"])
        elif hands:
            missing = [s for s in ("Left", "Right") if session.recipe.get(s) and s not in hands]
            if missing:
                self.result.setText("Bring your " + missing[0].lower() + " hand into view.")
            elif session.learned is not None:
                self.result.setText("Tracking · Repeat your movement.")
            else:
                mode = session.mode
                contacts = getattr(mode, "hands", getattr(mode, "pinches", {}))
                for side in ("Left", "Right"):
                    required = session.recipe[side]
                    if not required:
                        continue
                    contact = getattr(contacts.get(side), "finger", None)
                    actual = mode.custom.pose(hands[side], contact)
                    expected = "Point" if required == "Index only" else required
                    if actual not in Combinations.variants(expected):
                        self.result.setText(side + " hand · Try " + FingerSets.label(required))
                        break
                else:
                    self.result.setText("Pose matched · " + session.recipe["Motion"])
        else:
            self.result.setText("Show your hands to the camera.")
