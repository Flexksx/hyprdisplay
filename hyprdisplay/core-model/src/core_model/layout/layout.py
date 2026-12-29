from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from math import ceil
from types import MappingProxyType

from core_model.display import (
    Display,
    DisplayKey,
    DisplayScale,
    DisplaySet,
    DisplaySettings,
    DisplaySetup,
    NoDisplayModes,
    Position,
    Rotation,
    UnsupportedDisplayMode,
    best_mode,
    configure_display,
    right_edge,
    supports_mode,
)
from core_model.layout.key import LayoutKey


@dataclass(frozen=True, slots=True)
class ConnectedDisplaysChanged:
    pass


type LayoutResolution = DisplaySetup | ConnectedDisplaysChanged | UnsupportedDisplayMode


@dataclass(frozen=True, slots=True, init=False)
class Layout[Key: LayoutKey]:
    key: Key
    settings_by_display: Mapping[DisplayKey, DisplaySettings]

    __hash__ = None

    def __init__(
        self, key: Key, settings_by_display: Iterable[tuple[DisplayKey, DisplaySettings]]
    ) -> None:
        by_key: dict[DisplayKey, DisplaySettings] = {}
        for key_for_display, settings in settings_by_display:
            if key_for_display in by_key:
                raise ValueError("Layout has duplicate display keys")
            by_key[key_for_display] = settings
        object.__setattr__(self, "key", key)
        object.__setattr__(self, "settings_by_display", MappingProxyType(by_key))

    @property
    def display_set(self) -> DisplaySet:
        return DisplaySet(frozenset(self.settings_by_display))


def capture_layout[Key: LayoutKey](key: Key, current: Iterable[Display]) -> Layout[Key]:
    return Layout(key, ((display.key, display.settings) for display in current))


def _with_display_settings[Key: LayoutKey](
    layout: Layout[Key], key: DisplayKey, settings: DisplaySettings
) -> Layout[Key]:
    return Layout(layout.key, {**layout.settings_by_display, key: settings}.items())


def reposition_display[Key: LayoutKey](
    layout: Layout[Key], key: DisplayKey, position: Position
) -> Layout[Key]:
    return _with_display_settings(
        layout, key, replace(layout.settings_by_display[key], position=position)
    )


def place_new_display[Key: LayoutKey](
    layout: Layout[Key], display: Display
) -> Layout[Key] | NoDisplayModes:
    modes = display.available_modes
    if isinstance(modes, NoDisplayModes):
        return modes
    x = max(
        (
            right_edge(settings)
            for key, settings in layout.settings_by_display.items()
            if key != display.key
        ),
        default=0,
    )
    settings = replace(
        display.settings,
        mode=best_mode(modes),
        position=Position(ceil(x), 0),
        scale=DisplayScale(1),
        rotation=Rotation.NORMAL,
    )
    return _with_display_settings(layout, display.key, settings)


def resolve_layout[Key: LayoutKey](layout: Layout[Key], setup: DisplaySetup) -> LayoutResolution:
    if setup.display_set != layout.display_set:
        return ConnectedDisplaysChanged()
    configured_by_key: dict[DisplayKey, Display] = {}
    for key, settings in layout.settings_by_display.items():
        configured: Display | UnsupportedDisplayMode = configure_display(setup[key], settings)
        if isinstance(configured, UnsupportedDisplayMode):
            return configured
        configured_by_key[key] = configured
    return DisplaySetup(configured_by_key[key] for key in setup)


def configured_displays[Key: LayoutKey](
    layout: Layout[Key], setup: DisplaySetup
) -> tuple[Display, ...]:
    resolved = resolve_layout(layout, setup)
    match resolved:
        case ConnectedDisplaysChanged():
            raise ValueError("Connected displays have changed; refresh and try again")
        case UnsupportedDisplayMode(connector):
            raise ValueError(f"Invalid mode for {connector}")
    return tuple(resolved.values())


def remember_disabled_settings[Key: LayoutKey](
    layout: Layout[Key], current: Iterable[Display]
) -> tuple[Display, ...]:
    return tuple(_remember_disabled_display(layout, display) for display in current)


def _remember_disabled_display[Key: LayoutKey](layout: Layout[Key], display: Display) -> Display:
    if display.settings.enabled:
        return display
    settings = layout.settings_by_display.get(display.key)
    if settings is None or settings.enabled:
        return display
    if not supports_mode(display, settings.mode):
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
