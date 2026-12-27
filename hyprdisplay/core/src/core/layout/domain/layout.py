from dataclasses import dataclass

from core.display import DisplayKey, DisplaySettings


@dataclass(frozen=True, slots=True)
class LayoutDisplay:
    key: DisplayKey
    settings: DisplaySettings
    enabled: bool


@dataclass(frozen=True, slots=True)
class Layout:
    displays: tuple[LayoutDisplay, ...]

    def __post_init__(self) -> None:
        if len(self.display_keys) != len(self.displays):
            raise ValueError("Layout has duplicate display keys")

    @property
    def display_keys(self) -> frozenset[DisplayKey]:
        return frozenset(display.key for display in self.displays)
