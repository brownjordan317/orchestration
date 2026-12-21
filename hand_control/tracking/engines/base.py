from contextlib import AbstractContextManager
from time import monotonic

import cv2

from ...core.pipeline import Pipeline


class Tracker(AbstractContextManager):
    def __init__(self, mode, settings=None):
        self.configure(mode,settings)

    def configure(self, mode, settings=None):
        self.pipeline = Pipeline(mode, settings)

    def process(self, frame):
        return self.resolve(self.infer(frame))

    def infer(self, frame):
        h, w = frame.shape[:2]
        if w != 640:
            frame = cv2.resize(frame, (640, round(h * 640 / w)))
        start = monotonic()
        detections = self.detect(frame)
        return cv2.flip(frame, 1), detections, (monotonic()-start)*1000

    def resolve(self, result):
        view, self.detections, self.inference_ms = result
        self.extent = (view.shape[1], view.shape[0])
        hands, event = self.pipeline.process(self.detections)
        self.hands = hands
        preview = {side: [p[:2] for p in hand] for side, hand in hands.items()}
        return view, preview, event
