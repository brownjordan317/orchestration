from contextlib import AbstractContextManager

import cv2
import mediapipe as mp

from ..paths import MODEL


class HandTracker(AbstractContextManager):
    # Convert model labels to the user-facing sides for this mirrored feed.
    USER_SIDE = {"Left": "Right", "Right": "Left"}

    def __init__(self):
        vision = mp.tasks.vision
        options = vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL)),
            running_mode=vision.RunningMode.VIDEO, num_hands=2)
        self.tracker = vision.HandLandmarker.create_from_options(options)

    def detect(self, frame, timestamp):
        rgb = cv2.cvtColor(cv2.flip(frame, 1), cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self.tracker.detect_for_video(image, timestamp)
        h, w = rgb.shape[:2]
        hands = []
        for labels, landmarks in zip(result.handedness, result.hand_landmarks):
            side = self.USER_SIDE[labels[0].category_name]
            hands.append({"side": side, "score": float(labels[0].score),
                          "points": [(p.x*w, p.y*h, p.z*w) for p in landmarks]})
        return hands

    def __exit__(self, *exc):
        self.tracker.close()
