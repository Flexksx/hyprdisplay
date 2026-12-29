from dataclasses import dataclass, field
from enum import IntEnum
from math import isfinite

from core_model.display.display_mode import DisplayMode, Resolution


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
class Position:
    x: int
    y: int


@dataclass(frozen=True, slots=True)
class DisplaySettings:
    mode: DisplayMode
    position: Position
    scale: DisplayScale
    rotation: Rotation
    enabled: bool = field(default=True, kw_only=True)


def right_edge(settings: DisplaySettings) -> float:
    sideways = settings.rotation in (Rotation.CLOCKWISE_90, Rotation.CLOCKWISE_270)
    resolution: Resolution = settings.mode.resolution
    width = resolution.height if sideways else resolution.width
    return settings.position.x + width.value / settings.scale.value
