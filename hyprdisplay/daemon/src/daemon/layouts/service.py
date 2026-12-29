import logging
from dataclasses import dataclass
from pathlib import Path
from typing import assert_never

from core_model.display import (
    Display,
    DisplaySet,
    DisplaySetup,
    Position,
    UnsupportedDisplayMode,
    find_display_by_connector,
)
from core_model.layout import (
    ApplySettings,
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    DisplayAdded,
    DisplayRemoved,
    DisplaySetupChange,
    KeepCurrentSetup,
    Layout,
    LayoutKey,
    NoConnectedDisplays,
    SaveInitialDefault,
    SetupChangeRejection,
    StartupDecision,
    capture_layout,
    configured_displays,
    decide_layout_after_setup_change,
    find_layout,
    layout_at_startup,
    layout_names,
    layout_state,
    remember_disabled_settings,
    replace_layout,
    repositioned_layout,
    resolve_layout,
)
from daemon.displays import hyprland
from daemon.layouts import files

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class LayoutApplied:
    pass


@dataclass(frozen=True, slots=True)
class LayoutActivated:
    pass


@dataclass(frozen=True, slots=True)
class ActiveLayoutChanged:
    pass


@dataclass(frozen=True, slots=True)
class NamedLayoutNotFound:
    key: CustomLayoutKey


type ApplyLayoutOutcome = (
    LayoutApplied | ConnectedDisplaysChanged | UnsupportedDisplayMode | ActiveLayoutChanged
)
type ActivateOutcome = (
    LayoutActivated
    | ConnectedDisplaysChanged
    | NoConnectedDisplays
    | UnsupportedDisplayMode
    | NamedLayoutNotFound
)
type SaveNamedOutcome = (
    tuple[str, ...] | ConnectedDisplaysChanged | UnsupportedDisplayMode | NoConnectedDisplays
)


@dataclass(slots=True)
class LayoutSession:
    named: Layout[CustomLayoutKey] | None = None

    def active_layout_for(self, setup: DisplaySetup) -> Layout[CustomLayoutKey] | None:
        if self.named is not None and self.named.display_set == setup.display_set:
            return self.named
        return None


def initialize(*, hyprctl: str, layout_path: Path) -> None:
    setup = hyprland.read_display_setup(hyprctl)
    logging.info(
        "Detected monitors: %s",
        ", ".join(display.connector for display in setup.values()) or "none",
    )
    defaults = files.read_default_layouts(layout_path) if setup else []
    decision: StartupDecision = layout_at_startup(setup, defaults)
    match decision:
        case NoConnectedDisplays():
            return
        case SaveInitialDefault(layout):
            files.write_default_layouts(layout_path, replace_layout(layout, defaults))
            logging.info("Saved current layout")
        case ApplySettings(displays):
            hyprland.apply_displays(displays, executable=hyprctl)
            logging.info("Restored saved layout")
        case UnsupportedDisplayMode(connector):
            LOGGER.warning(
                "Keeping current settings for startup: saved mode unavailable on %s", connector
            )
        case ConnectedDisplaysChanged():
            LOGGER.warning("Keeping current settings for startup: connected displays changed")
        case _:
            assert_never(decision)


@dataclass(frozen=True, slots=True)
class SupersededMonitorEvent:
    pass


type MonitorEventOutcome = (
    SupersededMonitorEvent
    | KeepCurrentSetup
    | SetupChangeRejection
    | hyprland.MonitorRulesAcknowledged
    | hyprland.TopologyChangedDuringApply
)


def handle_display_setup_change(
    event: hyprland.MonitorEvent,
    *,
    session: LayoutSession,
    hyprctl: str,
    layout_path: Path,
) -> MonitorEventOutcome:
    setup: DisplaySetup = hyprland.read_display_setup(hyprctl)
    display: Display | None = find_display_by_connector(setup, event.connector)
    change: DisplaySetupChange
    match event:
        case hyprland.MonitorAdded():
            if display is None:
                return SupersededMonitorEvent()
            LOGGER.info("Monitor connected: %s", event.connector)
            change = DisplayAdded(display.key)
        case hyprland.MonitorRemoved():
            if display is not None:
                return SupersededMonitorEvent()
            LOGGER.info("Monitor disconnected: %s", event.connector)
            change = DisplayRemoved()
        case _:
            assert_never(event)

    if session.active_layout_for(setup) is not None:
        return KeepCurrentSetup()
    session.named = None
    decision = decide_layout_after_setup_change(
        setup, files.read_default_layouts(layout_path), change
    )
    match decision:
        case ApplySettings(displays):
            return hyprland.apply_event_layout(displays, executable=hyprctl)
        case KeepCurrentSetup() | ConnectedDisplaysChanged() | UnsupportedDisplayMode():
            return decision
    assert_never(decision)


def reposition(
    connector: str,
    position: Position,
    *,
    hyprctl: str,
    layout_path: Path,
) -> None:
    setup = hyprland.read_display_setup(hyprctl)
    defaults = files.read_default_layouts(layout_path)
    layout = repositioned_layout(setup, defaults, connector, position)
    hyprland.apply_displays(configured_displays(layout, setup), executable=hyprctl)
    files.write_default_layouts(layout_path, replace_layout(layout, defaults))


def state(
    *, session: LayoutSession, hyprctl: str, layout_path: Path
) -> tuple[tuple[Display, ...], tuple[str, ...], CustomLayoutKey | None]:
    setup = hyprland.read_display_setup(hyprctl)
    active_layout = session.active_layout_for(setup)
    displays = (
        remember_disabled_settings(active_layout, setup.values())
        if active_layout is not None
        else layout_state(setup, files.read_default_layouts(layout_path))
    )
    names = layout_names(
        setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    return displays, names, active_layout.key if active_layout is not None else None


def activate(
    key: LayoutKey,
    *,
    display_set: DisplaySet,
    session: LayoutSession,
    hyprctl: str,
    layout_path: Path,
) -> ActivateOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    if setup.display_set != display_set:
        return ConnectedDisplaysChanged()
    if not setup:
        return NoConnectedDisplays()
    defaults = files.read_default_layouts(layout_path)
    default = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    if isinstance(key, DefaultLayoutKey):
        if default is None:
            default = capture_layout(key, setup.values())
            files.write_default_layouts(layout_path, replace_layout(default, defaults))
            LOGGER.info("No saved Default; saved current monitor settings without changing them")
            session.named = None
            return LayoutActivated()
        resolved = resolve_layout(default, setup)
        if not isinstance(resolved, DisplaySetup):
            return resolved
        LOGGER.info("Activating Default on %s monitors", len(setup))
        hyprland.apply_displays(tuple(resolved.values()), executable=hyprctl)
        session.named = None
        return LayoutActivated()

    named_layout = _find_named(key, setup, layout_path)
    if isinstance(named_layout, NamedLayoutNotFound):
        return named_layout
    resolved = resolve_layout(named_layout, setup)
    if not isinstance(resolved, DisplaySetup):
        return resolved
    configured = tuple(resolved.values())
    LOGGER.info("Activating named layout %r on %s monitors", key.name, len(configured))
    if default is None:
        baseline = capture_layout(DefaultLayoutKey.KEY, setup.values())
        files.write_default_layouts(layout_path, replace_layout(baseline, defaults))
    hyprland.apply_displays(configured, executable=hyprctl)
    session.named = named_layout
    return LayoutActivated()


def apply(
    layout: Layout[DefaultLayoutKey],
    *,
    session: LayoutSession,
    hyprctl: str,
    layout_path: Path,
) -> ApplyLayoutOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    configured = resolve_layout(layout, setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    if session.active_layout_for(setup) is not None:
        return ActiveLayoutChanged()
    defaults = files.read_default_layouts(layout_path)
    hyprland.apply_displays(tuple(configured.values()), executable=hyprctl)
    session.named = None
    default = capture_layout(DefaultLayoutKey.KEY, configured.values())
    files.write_default_layouts(layout_path, replace_layout(default, defaults))
    return LayoutApplied()


def apply_named(
    layout: Layout[CustomLayoutKey],
    *,
    session: LayoutSession,
    hyprctl: str,
    layout_path: Path,
) -> ApplyLayoutOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    if layout.display_set != setup.display_set:
        return ConnectedDisplaysChanged()
    active = session.active_layout_for(setup)
    if active is None or active.key != layout.key:
        return ActiveLayoutChanged()
    configured = resolve_layout(layout, setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    named_path = _named_layout_path(layout_path)
    named = files.read_named_layouts(named_path)
    if find_layout(layout.key, setup.display_set, named) is None:
        return ActiveLayoutChanged()
    hyprland.apply_displays(tuple(configured.values()), executable=hyprctl)
    saved_layout = capture_layout(layout.key, configured.values())
    session.named = saved_layout
    files.write_named_layouts(named_path, replace_layout(saved_layout, named))
    return LayoutApplied()


def save_named(
    layout: Layout[CustomLayoutKey],
    *,
    hyprctl: str,
    layout_path: Path,
) -> SaveNamedOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    if not layout.settings_by_display:
        return NoConnectedDisplays()
    resolved = resolve_layout(layout, setup)
    if not isinstance(resolved, DisplaySetup):
        return resolved
    named_path = _named_layout_path(layout_path)
    named = files.read_named_layouts(named_path)
    saved = replace_layout(layout, named)
    files.write_named_layouts(named_path, saved)
    return layout_names(setup.display_set, saved)


@dataclass(frozen=True, slots=True)
class CannotDeleteActiveLayout:
    key: CustomLayoutKey


type LoadNamedOutcome = tuple[Display, ...] | SetupChangeRejection | NamedLayoutNotFound
type DeleteNamedOutcome = (
    tuple[str, ...] | ConnectedDisplaysChanged | NamedLayoutNotFound | CannotDeleteActiveLayout
)


def load_named(
    key: CustomLayoutKey,
    *,
    expected_displays: DisplaySet | None = None,
    hyprctl: str,
    layout_path: Path,
) -> LoadNamedOutcome:
    setup: DisplaySetup = hyprland.read_display_setup(hyprctl)
    if expected_displays is not None and setup.display_set != expected_displays:
        return ConnectedDisplaysChanged()
    layout = _find_named(key, setup, layout_path)
    if isinstance(layout, NamedLayoutNotFound):
        return layout
    resolved = resolve_layout(layout, setup)
    return tuple(resolved.values()) if isinstance(resolved, DisplaySetup) else resolved


def _find_named(
    key: CustomLayoutKey, setup: DisplaySetup, layout_path: Path
) -> Layout[CustomLayoutKey] | NamedLayoutNotFound:
    layout = find_layout(
        key, setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    return NamedLayoutNotFound(key) if layout is None else layout


def delete_named(
    key: CustomLayoutKey,
    *,
    expected_displays: DisplaySet | None = None,
    session: LayoutSession,
    hyprctl: str,
    layout_path: Path,
) -> DeleteNamedOutcome:
    setup: DisplaySetup = hyprland.read_display_setup(hyprctl)
    display_set: DisplaySet = setup.display_set
    if expected_displays is not None and display_set != expected_displays:
        return ConnectedDisplaysChanged()
    active = session.active_layout_for(setup)
    if active is not None and active.key == key:
        return CannotDeleteActiveLayout(key)
    named_path: Path = _named_layout_path(layout_path)
    layouts = files.read_named_layouts(named_path)
    layout = find_layout(key, display_set, layouts)
    if layout is None:
        return NamedLayoutNotFound(key)
    remaining = [candidate for candidate in layouts if candidate is not layout]
    files.write_named_layouts(named_path, remaining)
    return layout_names(display_set, remaining)


def _named_layout_path(layout_path: Path) -> Path:
    return layout_path.with_name("named-layouts.json")
