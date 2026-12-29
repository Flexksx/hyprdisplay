from collections.abc import Iterable
from dataclasses import dataclass
from typing import assert_never

from core_model.display import (
    Display,
    DisplayKey,
    DisplaySetup,
    NoDisplayModes,
    Position,
    UnsupportedDisplayMode,
    find_display_by_connector,
)
from core_model.layout.key import DefaultLayoutKey
from core_model.layout.layout import (
    ConnectedDisplaysChanged,
    Layout,
    capture_layout,
    place_new_display,
    remember_disabled_settings,
    reposition_display,
    resolve_layout,
)
from core_model.layout.matcher import find_layout


@dataclass(frozen=True, slots=True)
class DisplayAdded:
    key: DisplayKey


@dataclass(frozen=True, slots=True)
class DisplayRemoved:
    pass


type DisplaySetupChange = DisplayAdded | DisplayRemoved


@dataclass(frozen=True, slots=True)
class NoConnectedDisplays:
    pass


@dataclass(frozen=True, slots=True)
class KeepCurrentSetup:
    pass


@dataclass(frozen=True, slots=True)
class ApplySettings:
    displays: tuple[Display, ...]


type SetupChangeDecision = (
    ApplySettings | KeepCurrentSetup | ConnectedDisplaysChanged | UnsupportedDisplayMode
)
type SetupChangeRejection = ConnectedDisplaysChanged | UnsupportedDisplayMode


def decide_layout_after_setup_change(
    setup: DisplaySetup,
    defaults: Iterable[Layout[DefaultLayoutKey]],
    change: DisplaySetupChange,
) -> SetupChangeDecision:
    layout = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    if layout is None:
        match change:
            case DisplayRemoved():
                return KeepCurrentSetup()
            case DisplayAdded(key):
                display: Display | None = setup.get(key)
                if display is None:
                    return KeepCurrentSetup()
                placement = place_new_display(
                    capture_layout(DefaultLayoutKey.KEY, setup.values()), display
                )
                if isinstance(placement, NoDisplayModes):
                    return KeepCurrentSetup()
                layout = placement
            case _:
                assert_never(change)
    resolved = resolve_layout(layout, setup)
    return (
        ApplySettings(tuple(resolved.values())) if isinstance(resolved, DisplaySetup) else resolved
    )


@dataclass(frozen=True, slots=True)
class SaveInitialDefault:
    layout: Layout[DefaultLayoutKey]


type StartupDecision = (
    NoConnectedDisplays | SaveInitialDefault | ApplySettings | SetupChangeRejection
)


def layout_at_startup(
    setup: DisplaySetup, defaults: Iterable[Layout[DefaultLayoutKey]]
) -> StartupDecision:
    if not setup:
        return NoConnectedDisplays()
    saved: Layout[DefaultLayoutKey] | None = find_layout(
        DefaultLayoutKey.KEY, setup.display_set, defaults
    )
    if saved is None:
        return SaveInitialDefault(capture_layout(DefaultLayoutKey.KEY, setup.values()))
    resolved = resolve_layout(saved, setup)
    return (
        ApplySettings(tuple(resolved.values())) if isinstance(resolved, DisplaySetup) else resolved
    )


def layout_state(
    setup: DisplaySetup, defaults: Iterable[Layout[DefaultLayoutKey]]
) -> tuple[Display, ...]:
    saved = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    return (
        tuple(setup.values())
        if saved is None
        else remember_disabled_settings(saved, setup.values())
    )


def repositioned_layout(
    setup: DisplaySetup,
    defaults: Iterable[Layout[DefaultLayoutKey]],
    connector: str,
    position: Position,
) -> Layout[DefaultLayoutKey]:
    display = find_display_by_connector(setup, connector)
    if display is None:
        raise ValueError(f"Unknown display: {connector}")
    saved = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    layout = saved if saved is not None else capture_layout(DefaultLayoutKey.KEY, setup.values())
    return reposition_display(layout, display.key, position)
