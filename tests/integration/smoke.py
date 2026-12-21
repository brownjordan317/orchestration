import unittest
import numpy as np
from hand_control.tracking.engines import DockerTracker


class DockerTests(unittest.TestCase):
    def test_blank_frames(self):
        with DockerTracker("mouse") as tracker:
            for _ in range(3):
                view, hands, event = tracker.process(np.zeros((360, 480, 3), dtype=np.uint8))
                self.assertEqual(view.shape, (480, 640, 3))
                self.assertEqual(hands, {})
                self.assertEqual(event, {})


if __name__ == "__main__":
    unittest.main()
