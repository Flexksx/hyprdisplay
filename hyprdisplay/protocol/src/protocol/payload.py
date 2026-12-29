from dataclasses import dataclass

from core_model.display import (
    DisplayDimensionSize,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
    Position,
    RefreshRate,
    Resolution,
    Rotation,
)


@dataclass(frozen=True, slots=True)
class DisplayModePayload:
    width: DisplayDimensionSize
    height: DisplayDimensionSize
    refresh_rate: RefreshRate


def encode_mode(mode: DisplayMode) -> DisplayModePayload:
    return DisplayModePayload(mode.resolution.width, mode.resolution.height, mode.refresh_rate)


def decode_mode(payload: DisplayModePayload) -> DisplayMode:
    return DisplayMode(Resolution(payload.width, payload.height), payload.refresh_rate)


@dataclass(frozen=True, slots=True)
class DisplaySettingsPayload:
    mode: DisplayModePayload
    position: Position
    scale: DisplayScale
    rotation: Rotation


def encode_settings(settings: DisplaySettings) -> DisplaySettingsPayload:
    return DisplaySettingsPayload(
        mode=encode_mode(settings.mode),
        position=settings.position,
        scale=settings.scale,
        rotation=settings.rotation,
    )


def decode_settings(payload: DisplaySettingsPayload, *, enabled: bool) -> DisplaySettings:
    return DisplaySettings(
        mode=decode_mode(payload.mode),
        position=payload.position,
        scale=payload.scale,
        rotation=payload.rotation,
        enabled=enabled,
    )
