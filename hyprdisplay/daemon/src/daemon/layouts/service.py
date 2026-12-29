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
class ActiveProfileChanged:
    pass


type ApplyLayoutOutcome = (
    LayoutApplied | ConnectedDisplaysChanged | UnsupportedDisplayMode | ActiveProfileChanged
)


@dataclass(slots=True)
class ProfileSession:
    named: Layout[CustomLayoutKey] | None = None

    def profile_for(self, setup: DisplaySetup) -> Layout[CustomLayoutKey] | None:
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
    session: ProfileSession,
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

    if session.profile_for(setup) is not None:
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
    *, session: ProfileSession, hyprctl: str, layout_path: Path
) -> tuple[tuple[Display, ...], tuple[str, ...], CustomLayoutKey | None]:
    setup = hyprland.read_display_setup(hyprctl)
    profile = session.profile_for(setup)
    displays = (
        remember_disabled_settings(profile, setup.values())
        if profile is not None
        else layout_state(setup, files.read_default_layouts(layout_path))
    )
    names = layout_names(
        setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    return displays, names, profile.key if profile is not None else None


def activate(
    key: LayoutKey,
    *,
    display_set: DisplaySet,
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> None:
    setup = hyprland.read_display_setup(hyprctl)
    if setup.display_set != display_set:
        raise ValueError("Connected displays have changed; refresh and try again")
    if not setup:
        raise ValueError("No monitors connected")
    defaults = files.read_default_layouts(layout_path)
    default = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    if isinstance(key, DefaultLayoutKey):
        if default is None:
            default = capture_layout(key, setup.values())
            files.write_default_layouts(layout_path, replace_layout(default, defaults))
            LOGGER.info("No saved Default; saved current monitor settings without changing them")
        else:
            LOGGER.info("Activating Default on %s monitors", len(setup))
            hyprland.apply_displays(configured_displays(default, setup), executable=hyprctl)
        session.named = None
        return

    profile = _find_named(key, setup, layout_path)
    if isinstance(profile, NamedLayoutNotFound):
        raise ValueError("Unknown layout for connected displays")
    configured = configured_displays(profile, setup)
    LOGGER.info("Activating named layout %r on %s monitors", key.name, len(configured))
    if default is None:
        baseline = capture_layout(DefaultLayoutKey.KEY, setup.values())
        files.write_default_layouts(layout_path, replace_layout(baseline, defaults))
    hyprland.apply_displays(configured, executable=hyprctl)
    session.named = profile


def apply(
    layout: Layout[DefaultLayoutKey],
    *,
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> ApplyLayoutOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    configured = resolve_layout(layout, setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    if session.profile_for(setup) is not None:
        return ActiveProfileChanged()
    defaults = files.read_default_layouts(layout_path)
    hyprland.apply_displays(tuple(configured.values()), executable=hyprctl)
    session.named = None
    default = capture_layout(DefaultLayoutKey.KEY, configured.values())
    files.write_default_layouts(layout_path, replace_layout(default, defaults))
    return LayoutApplied()


def apply_named(
    layout: Layout[CustomLayoutKey],
    *,
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> ApplyLayoutOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    if layout.display_set != setup.display_set:
        return ConnectedDisplaysChanged()
    active = session.profile_for(setup)
    if active is None or active.key != layout.key:
        return ActiveProfileChanged()
    configured = resolve_layout(layout, setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    named_path = _named_layout_path(layout_path)
    named = files.read_named_layouts(named_path)
    if find_layout(layout.key, setup.display_set, named) is None:
        return ActiveProfileChanged()
    hyprland.apply_displays(tuple(configured.values()), executable=hyprctl)
    profile = capture_layout(layout.key, configured.values())
    session.named = profile
    files.write_named_layouts(named_path, replace_layout(profile, named))
    return LayoutApplied()


def save_named(
    layout: Layout[CustomLayoutKey],
    *,
    hyprctl: str,
    layout_path: Path,
) -> None:
    setup = hyprland.read_display_setup(hyprctl)
    configured_displays(layout, setup)
    if not layout.settings_by_display:
        raise ValueError("Connect a display before saving a named layout")
    named_path = _named_layout_path(layout_path)
    files.write_named_layouts(
        named_path, replace_layout(layout, files.read_named_layouts(named_path))
    )


@dataclass(frozen=True, slots=True)
class NamedLayoutNotFound:
    key: CustomLayoutKey


@dataclass(frozen=True, slots=True)
class CannotDeleteActiveProfile:
    key: CustomLayoutKey


type LoadNamedOutcome = tuple[Display, ...] | SetupChangeRejection | NamedLayoutNotFound
type DeleteNamedOutcome = (
    tuple[str, ...] | ConnectedDisplaysChanged | NamedLayoutNotFound | CannotDeleteActiveProfile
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
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> DeleteNamedOutcome:
    setup: DisplaySetup = hyprland.read_display_setup(hyprctl)
    display_set: DisplaySet = setup.display_set
    if expected_displays is not None and display_set != expected_displays:
        return ConnectedDisplaysChanged()
    active = session.profile_for(setup)
    if active is not None and active.key == key:
        return CannotDeleteActiveProfile(key)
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
