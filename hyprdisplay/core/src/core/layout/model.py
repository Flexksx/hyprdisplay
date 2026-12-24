from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import ceil
from typing import assert_never

from core.display import (
    Display,
    DisplayConfiguration,
    DisplayKey,
    DisplayScale,
    DisplaySettings,
    Position,
    Rotation,
    UnsupportedDisplayMode,
)


@dataclass(frozen=True, slots=True)
class LayoutDisplay:
    key: DisplayKey
    settings: DisplaySettings
    enabled: bool


@dataclass(frozen=True, slots=True)
class Layout:
    displays: tuple[LayoutDisplay, ...]

    def __post_init__(self) -> None:
        if len(self.display_keys) != len(self.displays):
            raise ValueError("Layout has duplicate display keys")

    @property
    def display_keys(self) -> frozenset[DisplayKey]:
        return frozenset(display.key for display in self.displays)


@dataclass(frozen=True, slots=True)
class ConnectedDisplaysChanged:
    pass


@dataclass(frozen=True, slots=True)
class ConnectedDisplays:
    configuration: DisplayConfiguration

    def __post_init__(self) -> None:
        if len(self.display_keys) != len(self.displays):
            raise ValueError("Connected displays have duplicate keys")

    @classmethod
    def from_displays(cls, displays: Iterable[Display]) -> ConnectedDisplays:
        return cls(DisplayConfiguration(displays))

    @property
    def displays(self) -> tuple[Display, ...]:
        return self.configuration.displays

    @property
    def display_keys(self) -> frozenset[DisplayKey]:
        return self.configuration.display_keys

    def capture_layout(self) -> Layout:
        return Layout(
            tuple(
                LayoutDisplay(display.key, display.settings, display.enabled)
                for display in self.displays
            )
        )

    def with_layout(self, layout: Layout) -> ConnectedDisplays:
        resolved = self.resolve_layout(layout)
        match resolved:
            case ConnectedDisplays():
                return resolved
            case ConnectedDisplaysChanged():
                raise ValueError("Connected displays have changed; refresh and try again")
            case UnsupportedDisplayMode(connector):
                raise ValueError(f"Invalid mode for {connector}")
        assert_never(resolved)

    def resolve_layout(
        self, layout: Layout
    ) -> ConnectedDisplays | ConnectedDisplaysChanged | UnsupportedDisplayMode:
        matches = self._match_layout(layout)
        if isinstance(matches, ConnectedDisplaysChanged):
            return matches
        updated: list[Display] = []
        for display, configuration in matches:
            configured = display.configure(configuration.settings, enabled=configuration.enabled)
            if isinstance(configured, UnsupportedDisplayMode):
                return configured
            updated.append(configured)
        return ConnectedDisplays.from_displays(updated)

    def remember_disabled_settings(self, saved: Layout) -> ConnectedDisplays:
        matches = self._match_layout(saved)
        if isinstance(matches, ConnectedDisplaysChanged):
            raise ValueError("Connected displays have changed; refresh and try again")
        updated: list[Display] = []
        for display, prior in matches:
            if display.enabled or prior.enabled:
                updated.append(display)
                continue
            settings = prior.settings
            if not display.supports_mode(settings.mode):
                settings = replace(settings, mode=display.settings.mode)
            updated.append(display.apply_settings(settings))
        return ConnectedDisplays.from_displays(updated)

    def _match_layout(
        self, saved: Layout
    ) -> tuple[tuple[Display, LayoutDisplay], ...] | ConnectedDisplaysChanged:
        if self.display_keys != saved.display_keys:
            return ConnectedDisplaysChanged()
        by_key = {display.key: display for display in saved.displays}
        return tuple((display, by_key[display.key]) for display in self.displays)

    def place_new_display(self, connector: str) -> ConnectedDisplays:
        connected = next((item for item in self.displays if item.connector == connector), None)
        if connected is None:
            raise ValueError(f"Connected display unavailable: {connector}")
        others = ConnectedDisplays.from_displays(
            display for display in self.displays if display != connected
        )
        return others.connect(connected)

    def connect(self, display: Display) -> ConnectedDisplays:
        if display.key in self.display_keys:
            raise ValueError("Display is already in the layout")
        x = max((item.settings.right_edge for item in self.displays), default=0)
        settings = DisplaySettings(
            display.preferred_mode, Position(ceil(x), 0), DisplayScale(1), Rotation.NORMAL
        )
        return ConnectedDisplays.from_displays((*self.displays, display.apply_settings(settings)))

    def reposition(self, connector: str, position: Position) -> ConnectedDisplays:
        display = next((item for item in self.displays if item.connector == connector), None)
        if display is None:
            raise ValueError(f"Unknown display: {connector}")
        moved = display.apply_settings(replace(display.settings, position=position))
        return ConnectedDisplays.from_displays(
            moved if item.key == moved.key else item for item in self.displays
        )
