from typing import Protocol

from core.display import Display
from core.layout.model import Layout


class LoadDisplays(Protocol):
    def __call__(self) -> list[Display]: ...


class ApplyDisplays(Protocol):
    def __call__(self, displays: tuple[Display, ...], /) -> None: ...


class ReadRememberedLayouts(Protocol):
    def __call__(self) -> list[Layout]: ...


class WriteRememberedLayouts(Protocol):
    def __call__(self, layouts: list[Layout], /) -> None: ...
