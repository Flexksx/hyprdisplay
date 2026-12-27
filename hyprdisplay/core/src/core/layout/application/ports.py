from typing import Protocol

from core.layout.domain.layout import Layout


class ReadRememberedLayouts(Protocol):
    def __call__(self) -> list[Layout]: ...


class WriteRememberedLayouts(Protocol):
    def __call__(self, layouts: list[Layout], /) -> None: ...
