from dataclasses import dataclass
from enum import IntEnum
from math import isfinite

__all__ = ["DisplayScale", "Rotation"]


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
