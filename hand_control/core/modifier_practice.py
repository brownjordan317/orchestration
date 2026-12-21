from .pipeline import Pipeline
from ..gestures.modifier_families import ModifierFamilies
from ..gestures.pinch import Pinch
from ..modes.mouse.bindings import Bindings


class ModifierPractice:
    """Measure a sustained pinch pair in preview without injecting desktop input."""

    def __init__(self, mode, config, recipe, learned=None):
        self.recipe = recipe
        self.pipeline = Pipeline(mode, config)
        self.key = recipe["Learn modifier"]
        self.detectors = {side: Pinch(self.pipeline.mode.comfort, lambda: self.pipeline.now)
                          for side in ("Left", "Right")}
        self.pair = self.started = self.mapping = None
        self.last = None
        self.success = False
        self.message = "Open both hands, then pinch with both."

    def process(self, detections, now):
        hands, _ = self.pipeline.process(detections, now)
        if self.success:
            return hands, {}
        if self.last is not None and now - self.last > .25:
            self.pair = None
        self.last = now
        pair = tuple(detector.update(hands[side]) if side in hands else None
                     for side, detector in self.detectors.items())
        left, right = pair
        if pair != self.pair or not all(pair):
            self.pair, self.started = pair, now
        if not all(pair):
            self.message = "Separate your fingertips, then hold both pinches together."
            return hands, {}
        button = self.pipeline.mode.action((("Left", left),))
        if button not in ModifierFamilies.BUTTONS:
            self.message = "Choose a left pinch assigned to a mouse button."
            return hands, {}
        config = self.pipeline.settings
        mapping = config.get(ModifierFamilies.FIELD, {})
        if right in mapping and mapping[right] != self.key:
            self.message = "That right pinch already has a modifier. Try another finger."
            return hands, {}
        candidate = mapping | {right:self.key}
        try:
            Bindings.load(config | {ModifierFamilies.FIELD:candidate})
        except ValueError as error:
            self.message = str(error)
            return hands, {}
        self.message = f"Hold steady · left {left} + right {right}"
        if now - self.started >= .65:
            self.mapping = candidate
            self.success = True
            self.message = (f"Right {right} → {ModifierFamilies.LABELS[self.key]} with any left click. "
                            f"Tested with {button} click.")
        return hands, {}
