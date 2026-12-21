from math import dist

from .pinch import Pinch


class OpenPalm:
    @staticmethod
    def matches(points):
        width = dist(points[5], points[17])
        wrist = points[0]
        # Compare distances from the wrist to allow rotated hands.
        return all(
            dist(points[i], wrist) > dist(points[i-2], wrist) + 0.18 * width
            and dist(points[i], points[4]) > 0.55 * width
            for i in Pinch.TIPS.values()
        ) and dist(points[4], points[5]) > 0.55 * width
