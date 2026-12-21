from collections.abc import Callable
from typing import Protocol

from core.layout import Layout
from core.saved_layouts.model import NamedLayout

type ReadConnectedLayout = Callable[[], Layout]


class NamedLayoutStore(Protocol):
    def read(self) -> list[NamedLayout]: ...

    def write(self, layouts: list[NamedLayout]) -> None: ...
