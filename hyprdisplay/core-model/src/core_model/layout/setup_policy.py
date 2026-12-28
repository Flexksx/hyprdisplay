from collections.abc import Iterable
from dataclasses import dataclass
from typing import assert_never

from core_model.display import Display, DisplaySetup, Position, UnsupportedDisplayMode
from core_model.layout.key import DefaultLayoutKey
from core_model.layout.layout import ConnectedDisplaysChanged, Layout
from core_model.layout.matcher import find_layout


@dataclass(frozen=True, slots=True)
class DisplayAdded:
    connector: str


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
            case DisplayAdded(connector):
                display = setup.find_connector(connector)
                if display is None:
                    return KeepCurrentSetup()
                layout = Layout.capture(DefaultLayoutKey.KEY, setup.displays).place_new_display(
                    display
                )
            case _:
                assert_never(change)
    resolved = layout.resolve(setup)
    return ApplySettings(resolved.displays) if isinstance(resolved, DisplaySetup) else resolved


def layout_at_startup(
    setup: DisplaySetup, defaults: Iterable[Layout[DefaultLayoutKey]]
) -> Layout[DefaultLayoutKey] | tuple[Display, ...] | NoConnectedDisplays:
    if not setup.displays:
        return NoConnectedDisplays()
    saved = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    if saved is not None:
        return saved.configured_displays(setup)
    return Layout.capture(DefaultLayoutKey.KEY, setup.displays)


def layout_state(
    setup: DisplaySetup, defaults: Iterable[Layout[DefaultLayoutKey]]
) -> tuple[Display, ...]:
    saved = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    return setup.displays if saved is None else saved.remember_disabled_settings(setup.displays)


def repositioned_layout(
    setup: DisplaySetup,
    defaults: Iterable[Layout[DefaultLayoutKey]],
    connector: str,
    position: Position,
) -> Layout[DefaultLayoutKey]:
    display = setup.find_connector(connector)
    if display is None:
        raise ValueError(f"Unknown display: {connector}")
    saved = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    layout = saved if saved is not None else Layout.capture(DefaultLayoutKey.KEY, setup.displays)
    return layout.reposition(display.key, position)
