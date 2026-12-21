from typing import Protocol
from ..gestures.comfort import Comfort
from .mouse import Mouse
from .media import Media
from .presentation import Presentation
from .navigation import Navigation


class Mode(Protocol):
    comfort: Comfort
    feedback: str | None

    def reset(self) -> None: ...
    def update(self, points: dict) -> dict: ...


MODES: dict[str, type[Mode]] = {"mouse": Mouse, "media": Media,
                                "presentation": Presentation, "navigation": Navigation}
