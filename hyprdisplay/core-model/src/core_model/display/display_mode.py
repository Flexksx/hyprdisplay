from dataclasses import dataclass
from math import isfinite
from typing import override


@dataclass(frozen=True, slots=True, order=True)
class DisplayDimensionSize:
    value: int

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("Display dimension must be non-negative")


@dataclass(frozen=True, slots=True, order=True)
class Resolution:
    width: DisplayDimensionSize
    height: DisplayDimensionSize


@dataclass(frozen=True, slots=True, order=True)
class RefreshRate:
    hertz: float

    def __post_init__(self) -> None:
        if not isfinite(self.hertz) or self.hertz <= 0:
            raise ValueError("Refresh rate must be finite and positive")

    @override
    def __str__(self) -> str:
        return f"{self.hertz}Hz"


@dataclass(frozen=True, slots=True, order=True)
class DisplayMode:
    resolution: Resolution
    refresh_rate: RefreshRate


@dataclass(frozen=True, slots=True)
class DisplayModes:
    modes: tuple[DisplayMode, *tuple[DisplayMode, ...]]

    def __post_init__(self) -> None:
        if len(self.modes) == 0:
            raise ValueError("DisplayModes requires at least one mode")

    def __contains__(self, mode: object) -> bool:
        return mode in self.modes


@dataclass(frozen=True, slots=True)
class NoDisplayModes:
    def __contains__(self, mode: object) -> bool:
        return False


def best_mode(modes: DisplayModes) -> DisplayMode:
    return max(modes.modes)
