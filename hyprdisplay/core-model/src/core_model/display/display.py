from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from typing import NewType

from core_model.display.display_mode import DisplayMode, DisplayModes, NoDisplayModes
from core_model.display.display_settings import DisplaySettings


@dataclass(frozen=True, slots=True)
class DisplayKey:
    make: str
    model: str
    serial: str

    def __post_init__(self) -> None:
        if not (self.make.strip() or self.model.strip() or self.serial.strip()):
            raise ValueError("Display key must not be empty")


DisplaySet = NewType("DisplaySet", frozenset[DisplayKey])


@dataclass(frozen=True, slots=True)
class UnsupportedDisplayMode:
    connector: str


@dataclass(frozen=True, slots=True)
class Display:
    key: DisplayKey
    settings: DisplaySettings
    available_modes: DisplayModes | NoDisplayModes = field(default_factory=NoDisplayModes)
    connector: str = ""


def display_set_from_displays(displays: Iterable[Display]) -> DisplaySet:
    return DisplaySet(frozenset(display.key for display in displays))


def supports_mode(display: Display, mode: DisplayMode) -> bool:
    return mode in display.available_modes


def configure_display(
    display: Display, settings: DisplaySettings
) -> Display | UnsupportedDisplayMode:
    if not supports_mode(display, settings.mode):
        return UnsupportedDisplayMode(display.connector)
    return replace(display, settings=settings)


def disable_display(display: Display) -> Display:
    return replace(display, settings=replace(display.settings, enabled=False))


def enable_display(display: Display) -> Display:
    return replace(display, settings=replace(display.settings, enabled=True))
