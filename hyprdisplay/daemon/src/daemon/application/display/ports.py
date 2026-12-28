from typing import Protocol

from core_model.display import Display, DisplaySetup


class LoadDisplaySetup(Protocol):
    def __call__(self) -> DisplaySetup: ...


class ApplyDisplays(Protocol):
    def __call__(self, displays: tuple[Display, ...], /) -> None: ...
