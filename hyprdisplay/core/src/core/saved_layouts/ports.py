from typing import Protocol

from core.layout import Layout
from core.saved_layouts.model import NamedLayout


class ReadConnectedLayout(Protocol):
    def __call__(self) -> Layout: ...


class ReadNamedLayouts(Protocol):
    def __call__(self) -> list[NamedLayout]: ...


class WriteNamedLayouts(Protocol):
    def __call__(self, layouts: list[NamedLayout], /) -> None: ...
