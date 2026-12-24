from dataclasses import dataclass
from enum import IntEnum
from math import isfinite

from core.display.domain.refresh_rate import RefreshRate
from core.display.domain.resolution import DisplayDimensionSize, Resolution


class Rotation(IntEnum):
    NORMAL = 0
    CLOCKWISE_90 = 90
    CLOCKWISE_180 = 180
    CLOCKWISE_270 = 270


@dataclass(frozen=True, slots=True)
class DisplayScale:
    value: float

    def __post_init__(self) -> None:
        if not isfinite(self.value) or self.value <= 0:
            raise ValueError("Scale must be finite and positive")


@dataclass(frozen=True, slots=True)
class DisplayMode:
    width: DisplayDimensionSize
    height: DisplayDimensionSize
    refresh_rate: RefreshRate

    @property
    def resolution(self) -> Resolution:
        return Resolution(self.width, self.height)


@dataclass(frozen=True, slots=True)
class Position:
    x: int
    y: int


@dataclass(frozen=True, slots=True)
class DisplaySettings:
    mode: DisplayMode
    position: Position
    scale: DisplayScale
    rotation: Rotation

    @property
    def right_edge(self) -> float:
        sideways = self.rotation in (Rotation.CLOCKWISE_90, Rotation.CLOCKWISE_270)
        width = self.mode.height if sideways else self.mode.width
        return self.position.x + width.value / self.scale.value
