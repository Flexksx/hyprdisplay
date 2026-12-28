from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DisplayDimensionSize:
    value: int

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("Display dimension must be non-negative")


@dataclass(frozen=True, slots=True)
class Resolution:
    width: DisplayDimensionSize
    height: DisplayDimensionSize

    def __lt__(self, other: Resolution) -> bool:
        return (self.width.value * self.height.value, self.width.value, self.height.value) < (
            other.width.value * other.height.value,
            other.width.value,
            other.height.value,
        )

    def __gt__(self, other: Resolution) -> bool:
        return other < self
