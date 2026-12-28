from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from math import ceil
from types import MappingProxyType

from core_model.display import (
    Display,
    DisplayKey,
    DisplayNotFound,
    DisplayScale,
    DisplaySet,
    DisplaySettings,
    DisplaySetup,
    Position,
    Rotation,
    UnsupportedDisplayMode,
)
from core_model.layout.key import LayoutKey


@dataclass(frozen=True, slots=True)
class ConnectedDisplaysChanged:
    pass


type LayoutResolution = DisplaySetup | ConnectedDisplaysChanged | UnsupportedDisplayMode


@dataclass(frozen=True, slots=True, init=False)
class Layout[Key: LayoutKey]:
    key: Key
    displays: Mapping[DisplayKey, DisplaySettings]

    def __init__(self, key: Key, displays: Iterable[tuple[DisplayKey, DisplaySettings]]) -> None:
        by_key: dict[DisplayKey, DisplaySettings] = {}
        for key_for_display, settings in displays:
            if key_for_display in by_key:
                raise ValueError("Layout has duplicate display keys")
            by_key[key_for_display] = settings
        object.__setattr__(self, "key", key)
        object.__setattr__(self, "displays", MappingProxyType(by_key))

    @property
    def display_set(self) -> DisplaySet:
        return DisplaySet(self.displays)

    @staticmethod
    def capture[CapturedKey: LayoutKey](
        key: CapturedKey, current: Iterable[Display]
    ) -> Layout[CapturedKey]:
        return Layout(key, ((display.key, display.settings) for display in current))

    def configure(self, settings: Mapping[DisplayKey, DisplaySettings]) -> Layout[Key]:
        return Layout(self.key, {**self.displays, **settings}.items())

    def reposition(self, key: DisplayKey, position: Position) -> Layout[Key]:
        return self.configure({key: replace(self.displays[key], position=position)})

    def place_new_display(self, display: Display) -> Layout[Key]:
        x = max(
            (settings.right_edge for key, settings in self.displays.items() if key != display.key),
            default=0,
        )
        settings = replace(
            display.settings,
            mode=display.preferred_mode,
            position=Position(ceil(x), 0),
            scale=DisplayScale(1),
            rotation=Rotation.NORMAL,
        )
        return self.configure({display.key: settings})

    def resolve(self, setup: DisplaySetup) -> LayoutResolution:
        if setup.display_set != self.display_set:
            return ConnectedDisplaysChanged()
        configured = setup.with_settings(self.displays)
        return ConnectedDisplaysChanged() if isinstance(configured, DisplayNotFound) else configured

    def configured_displays(self, setup: DisplaySetup) -> tuple[Display, ...]:
        resolved = self.resolve(setup)
        match resolved:
            case ConnectedDisplaysChanged():
                raise ValueError("Connected displays have changed; refresh and try again")
            case UnsupportedDisplayMode(connector):
                raise ValueError(f"Invalid mode for {connector}")
        return resolved.displays

    def remember_disabled_settings(self, current: Iterable[Display]) -> tuple[Display, ...]:
        return tuple(self._remember_disabled_display(display) for display in current)

    def _remember_disabled_display(self, display: Display) -> Display:
        if display.settings.enabled:
            return display
        settings = self.displays.get(display.key)
        if settings is None or settings.enabled:
            return display
        if not display.supports_mode(settings.mode):
            settings = replace(settings, mode=display.settings.mode)
        return replace(display, settings=settings)


def replace_layout[Key: LayoutKey](
    replacement: Layout[Key], layouts: Iterable[Layout[Key]]
) -> list[Layout[Key]]:
    display_set = replacement.display_set
    remaining = [
        layout
        for layout in layouts
        if layout.key != replacement.key or layout.display_set != display_set
    ]
    return [*remaining, replacement]
