from dataclasses import dataclass, replace
from enum import IntEnum
from math import isfinite
from typing import override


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
class DisplayIdentity:
    make: str
    model: str
    serial: str

    def __post_init__(self) -> None:
        if not (self.make.strip() or self.model.strip() or self.serial.strip()):
            raise ValueError("Display identity must not be empty")


@dataclass(frozen=True, slots=True)
class DisplayDimensionSize:
    value: int

    def __post_init__(self) -> None:
        if self.value < 0:
            raise ValueError("Display dimension must be non-negative")


@dataclass(frozen=True, slots=True, order=True)
class RefreshRate:
    hertz: float

    def __post_init__(self) -> None:
        if not isfinite(self.hertz) or self.hertz <= 0:
            raise ValueError("Refresh rate must be finite and positive")

    @override
    def __str__(self) -> str:
        return f"{self.hertz}Hz"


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


@dataclass(frozen=True, slots=True, kw_only=True)
class DisplayChange:
    connector: str
    identity: DisplayIdentity
    mode: DisplayMode
    position: Position
    enabled: bool = True
    scale: DisplayScale | None = None
    rotation: Rotation | None = None


@dataclass(frozen=True, slots=True)
class Display:
    identity: DisplayIdentity
    settings: DisplaySettings
    available_modes: tuple[DisplayMode, ...] = ()
    connector: str = ""
    enabled: bool = True

    @property
    def preferred_mode(self) -> DisplayMode:
        if not self.available_modes:
            raise ValueError("Display has no available modes")
        return max(self.available_modes, key=lambda mode: (mode.resolution, mode.refresh_rate))

    def apply_settings(self, settings: DisplaySettings) -> Display:
        return replace(self, settings=settings)

    def reconfigure(self, change: DisplayChange) -> Display:
        if (change.identity, change.connector) != (self.identity, self.connector):
            raise ValueError(f"Display changed on {change.connector}; refresh and try again")
        if change.mode not in self.available_modes:
            raise ValueError(f"Invalid mode for {self.connector}")
        settings = DisplaySettings(
            mode=change.mode,
            position=change.position,
            scale=change.scale if change.scale is not None else self.settings.scale,
            rotation=change.rotation if change.rotation is not None else self.settings.rotation,
        )
        return replace(self, settings=settings, enabled=change.enabled)

    def remember_disabled_settings(self, prior: Display) -> Display:
        if self.enabled or prior.enabled:
            return self
        settings = prior.settings
        if settings.mode not in self.available_modes:
            settings = replace(settings, mode=self.settings.mode)
        return self.apply_settings(settings)
