import argparse
import statistics
import time
import cv2
from hand_control.tracking.engines import ENGINES


class Benchmark:
    @staticmethod
    def run():
        parser = argparse.ArgumentParser()
        parser.add_argument("photo")
        parser.add_argument("--engine", default="docker")
        args = parser.parse_args()
        image = cv2.imread(args.photo)
        times = []
        with ENGINES[args.engine]("mouse") as tracker:
            for i in range(35):
                start = time.perf_counter()
                _, hands, _ = tracker.process(image)
                if i >= 5:
                    times.append((time.perf_counter()-start)*1000)
        print(len(hands), "hands, median ms", round(statistics.median(times), 2),
              "fps", round(1000/statistics.mean(times), 1))


if __name__ == "__main__":
    Benchmark.run()
