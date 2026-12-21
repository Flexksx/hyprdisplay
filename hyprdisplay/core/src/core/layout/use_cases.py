from enum import Enum, auto

from core.display import Display, DisplayChange, Position
from core.layout.model import Layout
from core.layout.ports import (
    ApplyDisplays,
    LoadDisplays,
    ReadRememberedLayouts,
    WriteRememberedLayouts,
)


class StartupAction(Enum):
    NO_DISPLAYS = auto()
    SAVED = auto()
    RESTORED = auto()


def initialize(
    displays: list[Display],
    *,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
    write_remembered: WriteRememberedLayouts,
) -> StartupAction:
    current = Layout.from_connected_displays(tuple(displays))
    if not current.displays:
        return StartupAction.NO_DISPLAYS
    saved = _recent_for(current, read_remembered())
    if saved is None:
        _remember(current, read_remembered(), write_remembered)
        return StartupAction.SAVED
    _apply_layout(current.restore(saved), apply_displays)
    return StartupAction.RESTORED


def reconcile(
    added_connector: str | None = None,
    *,
    load_displays: LoadDisplays,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
) -> None:
    current = connected(load_displays=load_displays)
    layout = _restore_or_place(current, read_remembered(), added_connector)
    _apply_layout(layout, apply_displays)


def reposition(
    connector: str,
    position: Position,
    *,
    load_displays: LoadDisplays,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
    write_remembered: WriteRememberedLayouts,
) -> None:
    current = connected(load_displays=load_displays)
    layout = _restore_or_place(current, read_remembered()).reposition(connector, position)
    _apply_layout(layout, apply_displays)
    _remember(layout, read_remembered(), write_remembered)


def state(*, load_displays: LoadDisplays, read_remembered: ReadRememberedLayouts) -> Layout:
    current = connected(load_displays=load_displays)
    saved = _recent_for(current, read_remembered())
    return current if saved is None else current.remember_disabled_settings(saved)


def apply(
    changes: tuple[DisplayChange, ...],
    *,
    load_displays: LoadDisplays,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
    write_remembered: WriteRememberedLayouts,
) -> None:
    layout = connected(load_displays=load_displays).with_changes(changes)
    _apply_layout(layout, apply_displays)
    _remember(layout, read_remembered(), write_remembered)


def connected(*, load_displays: LoadDisplays) -> Layout:
    return Layout.from_connected_displays(tuple(load_displays()))


def _restore_or_place(
    current: Layout, remembered: list[Layout], added_connector: str | None = None
) -> Layout:
    saved = _recent_for(current, remembered)
    if saved is not None:
        return current.restore(saved)
    return current if added_connector is None else current.place_new_display(added_connector)


def _apply_layout(layout: Layout, apply_displays: ApplyDisplays) -> None:
    layout.require_enabled_display()
    apply_displays(layout.displays)


def _recent_for(current: Layout, remembered: list[Layout]) -> Layout | None:
    return next((layout for layout in remembered if current.matches_displays(layout)), None)


def _remember(
    layout: Layout, remembered: list[Layout], write_remembered: WriteRememberedLayouts
) -> None:
    recent = [item for item in remembered if not layout.matches_displays(item)]
    write_remembered([*recent, layout])
