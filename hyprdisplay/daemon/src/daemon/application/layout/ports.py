from typing import Protocol

from core_model.layout import Layout, LayoutKey


class ReadLayouts[Key: LayoutKey](Protocol):
    def __call__(self) -> list[Layout[Key]]: ...


class WriteLayouts[Key: LayoutKey](Protocol):
    def __call__(self, layouts: list[Layout[Key]], /) -> None: ...
