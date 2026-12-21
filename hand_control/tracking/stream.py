import json

import cv2
import numpy as np


class FrameStream:
    def __init__(self, source, sink):
        self.source = source
        self.sink = sink

    def send(self, value):
        print(json.dumps(value), file=self.sink, flush=True)

    def __iter__(self):
        while header := self.source.read(4):
            size = int.from_bytes(header, "big")
            if len(header) != 4 or not 0 < size <= 4_000_000:
                raise ValueError("Invalid frame header")
            data = self.source.read(size)
            if len(data) != size:
                raise EOFError("Incomplete frame")
            yield cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
