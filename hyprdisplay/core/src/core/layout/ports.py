from collections.abc import Callable
from typing import Protocol

from core.display import Display
from core.layout.model import Layout

type LoadDisplays = Callable[[], list[Display]]
type ApplyDisplays = Callable[[tuple[Display, ...]], None]


class RememberedLayouts(Protocol):
    def read(self) -> list[Layout]: ...

    def write(self, layouts: list[Layout]) -> None: ...
