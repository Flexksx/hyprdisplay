from dataclasses import dataclass
from enum import Enum, auto

from core.display import Display, Position, UnsupportedDisplayMode
from core.display.application.ports import ApplyDisplays, LoadDisplays
from core.display.application.use_cases import list_connected_displays
from core.layout.application.ports import ReadRememberedLayouts, WriteRememberedLayouts
from core.layout.domain.connected_displays import ConnectedDisplays, ConnectedDisplaysChanged
from core.layout.domain.layout import Layout


class StartupAction(Enum):
    NO_DISPLAYS = auto()
    SAVED = auto()
    RESTORED = auto()


@dataclass(frozen=True, slots=True)
class LayoutApplied:
    pass


type ApplyLayoutOutcome = LayoutApplied | ConnectedDisplaysChanged | UnsupportedDisplayMode


def initialize(
    displays: list[Display],
    *,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
    write_remembered: WriteRememberedLayouts,
) -> StartupAction:
    current = ConnectedDisplays.from_displays(displays)
    if not current.displays:
        return StartupAction.NO_DISPLAYS
    saved = _recent_for(current, read_remembered())
    if saved is None:
        _remember(current.capture_layout(), read_remembered(), write_remembered)
        return StartupAction.SAVED
    apply_displays(current.with_layout(saved).displays)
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
    apply_displays(layout.displays)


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
    apply_displays(layout.displays)
    _remember(layout.capture_layout(), read_remembered(), write_remembered)


def state(
    *, load_displays: LoadDisplays, read_remembered: ReadRememberedLayouts
) -> ConnectedDisplays:
    current = connected(load_displays=load_displays)
    saved = _recent_for(current, read_remembered())
    return current if saved is None else current.remember_disabled_settings(saved)


def apply(
    layout: Layout,
    *,
    load_displays: LoadDisplays,
    apply_displays: ApplyDisplays,
    read_remembered: ReadRememberedLayouts,
    write_remembered: WriteRememberedLayouts,
) -> ApplyLayoutOutcome:
    configured = connected(load_displays=load_displays).resolve_layout(layout)
    if not isinstance(configured, ConnectedDisplays):
        return configured
    apply_displays(configured.displays)
    _remember(layout, read_remembered(), write_remembered)
    return LayoutApplied()


def connected(*, load_displays: LoadDisplays) -> ConnectedDisplays:
    return ConnectedDisplays(list_connected_displays(load_displays=load_displays))


def _restore_or_place(
    current: ConnectedDisplays, remembered: list[Layout], added_connector: str | None = None
) -> ConnectedDisplays:
    saved = _recent_for(current, remembered)
    if saved is not None:
        return current.with_layout(saved)
    return current if added_connector is None else current.place_new_display(added_connector)


def _recent_for(current: ConnectedDisplays, remembered: list[Layout]) -> Layout | None:
    return next(
        (layout for layout in remembered if current.display_keys == layout.display_keys), None
    )


def _remember(
    layout: Layout, remembered: list[Layout], write_remembered: WriteRememberedLayouts
) -> None:
    recent = [item for item in remembered if layout.display_keys != item.display_keys]
    write_remembered([*recent, layout])
