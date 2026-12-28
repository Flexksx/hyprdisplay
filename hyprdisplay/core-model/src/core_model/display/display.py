from collections.abc import Iterable
from dataclasses import dataclass, replace

from core_model.display.display_settings import DisplayMode, DisplaySettings


@dataclass(frozen=True, slots=True)
class DisplayKey:
    make: str
    model: str
    serial: str

    def __post_init__(self) -> None:
        if not (self.make.strip() or self.model.strip() or self.serial.strip()):
            raise ValueError("Display key must not be empty")


@dataclass(frozen=True, slots=True, init=False)
class DisplaySet:
    keys: frozenset[DisplayKey]

    def __init__(self, keys: Iterable[DisplayKey]) -> None:
        object.__setattr__(self, "keys", frozenset(keys))

    @classmethod
    def from_displays(cls, displays: Iterable[Display]) -> DisplaySet:
        return cls(display.key for display in displays)


@dataclass(frozen=True, slots=True)
class UnsupportedDisplayMode:
    connector: str


@dataclass(frozen=True, slots=True)
class Display:
    key: DisplayKey
    settings: DisplaySettings
    available_modes: tuple[DisplayMode, ...] = ()
    connector: str = ""

    @property
    def preferred_mode(self) -> DisplayMode:
        if not self.available_modes:
            raise ValueError("Display has no available modes")
        return max(self.available_modes, key=lambda mode: (mode.resolution, mode.refresh_rate))

    def supports_mode(self, mode: DisplayMode) -> bool:
        return mode in self.available_modes

    def configure(self, settings: DisplaySettings) -> Display | UnsupportedDisplayMode:
        if not self.supports_mode(settings.mode):
            return UnsupportedDisplayMode(self.connector)
        return replace(self, settings=settings)

    def disable(self) -> Display:
        return replace(self, settings=replace(self.settings, enabled=False))

    def enable(self) -> Display:
        return replace(self, settings=replace(self.settings, enabled=True))
