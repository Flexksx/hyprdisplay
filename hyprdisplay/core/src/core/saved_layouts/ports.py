from typing import Protocol

from core.layout import ConnectedDisplays
from core.saved_layouts.model import NamedLayout


class ReadConnectedDisplays(Protocol):
    def __call__(self) -> ConnectedDisplays: ...


class ReadNamedLayouts(Protocol):
    def __call__(self) -> list[NamedLayout]: ...


class WriteNamedLayouts(Protocol):
    def __call__(self, layouts: list[NamedLayout], /) -> None: ...
