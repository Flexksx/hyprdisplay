from typing import Protocol

from core.display.domain.display import Display


class LoadDisplays(Protocol):
    def __call__(self) -> list[Display]: ...


class ApplyDisplays(Protocol):
    def __call__(self, displays: tuple[Display, ...], /) -> None: ...
