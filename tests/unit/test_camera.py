from threading import Event
import unittest
from unittest.mock import patch

from hand_control.desktop.camera import Camera


class CameraTests(unittest.TestCase):
    @patch("hand_control.desktop.camera.cv2.VideoCapture")
    def test_latest_frame_replaces_backlog(self, capture):
        ready, finish = Event(), Event()

        def frames():
            for i in range(10):
                yield True, i
            ready.set()
            finish.wait(2)
            yield False, None

        capture.return_value.read.side_effect = frames()
        with Camera(0) as camera:
            try:
                self.assertTrue(ready.wait(1))
                self.assertEqual(camera.read(), 9)
            finally:
                finish.set()
        capture.return_value.release.assert_called_once()
