from dataclasses import dataclass
from math import isfinite
from typing import override


@dataclass(frozen=True, slots=True, order=True)
class RefreshRate:
    hertz: float

    def __post_init__(self) -> None:
        if not isfinite(self.hertz) or self.hertz <= 0:
            raise ValueError("Refresh rate must be finite and positive")

    @override
    def __str__(self) -> str:
        return f"{self.hertz}Hz"
