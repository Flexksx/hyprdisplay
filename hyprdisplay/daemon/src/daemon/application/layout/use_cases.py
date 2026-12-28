from dataclasses import dataclass
from enum import Enum, auto
from typing import assert_never

from core_model.display import Display, DisplaySetup, Position, UnsupportedDisplayMode
from core_model.layout import (
    ApplySettings,
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    DisplaySetupChange,
    KeepCurrentSetup,
    Layout,
    NoConnectedDisplays,
    SetupChangeRejection,
    decide_layout_after_setup_change,
    find_layout,
    layout_at_startup,
    layout_names,
    layout_state,
    replace_layout,
    repositioned_layout,
)
from daemon.application.display.ports import ApplyDisplays, LoadDisplaySetup
from daemon.application.layout.ports import ReadLayouts, WriteLayouts


class StartupAction(Enum):
    NO_DISPLAYS = auto()
    SAVED = auto()
    RESTORED = auto()


@dataclass(frozen=True, slots=True)
class LayoutApplied:
    pass


type ApplyLayoutOutcome = LayoutApplied | ConnectedDisplaysChanged | UnsupportedDisplayMode


def initialize(
    setup: DisplaySetup,
    *,
    apply_displays: ApplyDisplays,
    read_remembered: ReadLayouts[DefaultLayoutKey],
    write_remembered: WriteLayouts[DefaultLayoutKey],
) -> StartupAction:
    defaults = read_remembered() if setup.displays else []
    decision = layout_at_startup(setup, defaults)
    match decision:
        case NoConnectedDisplays():
            return StartupAction.NO_DISPLAYS
        case Layout():
            write_remembered(replace_layout(decision, defaults))
            return StartupAction.SAVED
        case tuple():
            apply_displays(decision)
            return StartupAction.RESTORED


def handle_display_setup_change(
    change: DisplaySetupChange,
    *,
    load_display_setup: LoadDisplaySetup,
    apply_displays: ApplyDisplays,
    read_remembered: ReadLayouts[DefaultLayoutKey],
) -> SetupChangeRejection | None:
    setup = load_display_setup()
    decision = decide_layout_after_setup_change(setup, read_remembered(), change)
    match decision:
        case ApplySettings(displays):
            apply_displays(displays)
            return None
        case KeepCurrentSetup():
            return None
        case ConnectedDisplaysChanged() | UnsupportedDisplayMode():
            return decision
    assert_never(decision)


def reposition(
    connector: str,
    position: Position,
    *,
    load_display_setup: LoadDisplaySetup,
    apply_displays: ApplyDisplays,
    read_remembered: ReadLayouts[DefaultLayoutKey],
    write_remembered: WriteLayouts[DefaultLayoutKey],
) -> None:
    setup = load_display_setup()
    defaults = read_remembered()
    layout = repositioned_layout(setup, defaults, connector, position)
    apply_displays(layout.configured_displays(setup))
    write_remembered(replace_layout(layout, defaults))


def state(
    *, load_display_setup: LoadDisplaySetup, read_remembered: ReadLayouts[DefaultLayoutKey]
) -> tuple[Display, ...]:
    setup = load_display_setup()
    return layout_state(setup, read_remembered())


def apply(
    layout: Layout[DefaultLayoutKey],
    *,
    load_display_setup: LoadDisplaySetup,
    apply_displays: ApplyDisplays,
    read_remembered: ReadLayouts[DefaultLayoutKey],
    write_remembered: WriteLayouts[DefaultLayoutKey],
) -> ApplyLayoutOutcome:
    setup = load_display_setup()
    configured = layout.resolve(setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    remembered = read_remembered()
    apply_displays(configured.displays)
    default = Layout.capture(DefaultLayoutKey.KEY, configured.displays)
    write_remembered(replace_layout(default, remembered))
    return LayoutApplied()


def named_layouts(
    current: tuple[Display, ...], *, read_named: ReadLayouts[CustomLayoutKey]
) -> tuple[str, ...]:
    return layout_names(DisplaySetup(current).display_set, read_named())


def save_named(
    layout: Layout[CustomLayoutKey],
    *,
    load_display_setup: LoadDisplaySetup,
    read_named: ReadLayouts[CustomLayoutKey],
    write_named: WriteLayouts[CustomLayoutKey],
) -> None:
    setup = load_display_setup()
    layout.configured_displays(setup)
    if not layout.displays:
        raise ValueError("Connect a display before saving a named layout")
    write_named(replace_layout(layout, read_named()))


def load_named(
    key: CustomLayoutKey,
    *,
    load_display_setup: LoadDisplaySetup,
    read_named: ReadLayouts[CustomLayoutKey],
) -> tuple[Display, ...]:
    setup = load_display_setup()
    layout = find_layout(key, setup.display_set, read_named())
    if layout is None:
        raise ValueError("Unknown layout for connected displays")
    return layout.configured_displays(setup)


def delete_named(
    key: CustomLayoutKey,
    *,
    load_display_setup: LoadDisplaySetup,
    read_named: ReadLayouts[CustomLayoutKey],
    write_named: WriteLayouts[CustomLayoutKey],
) -> tuple[str, ...]:
    setup = load_display_setup()
    display_set = setup.display_set
    layouts = read_named()
    layout = find_layout(key, display_set, layouts)
    if layout is None:
        raise ValueError("Unknown layout for connected displays")
    remaining = [candidate for candidate in layouts if candidate is not layout]
    write_named(remaining)
    return layout_names(display_set, remaining)
