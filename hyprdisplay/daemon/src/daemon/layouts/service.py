import logging
from dataclasses import dataclass
from pathlib import Path
from typing import assert_never

from core_model.display import Display, DisplaySet, DisplaySetup, Position, UnsupportedDisplayMode
from core_model.layout import (
    ApplySettings,
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    DisplaySetupChange,
    KeepCurrentSetup,
    Layout,
    LayoutKey,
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
        ", ".join(display.connector for display in setup.displays) or "none",
    )
    defaults = files.read_default_layouts(layout_path) if setup.displays else []
    match layout_at_startup(setup, defaults):
        case NoConnectedDisplays():
            return
        case Layout() as layout:
            files.write_default_layouts(layout_path, replace_layout(layout, defaults))
            logging.info("Saved current layout")
        case tuple() as displays:
            hyprland.apply_displays(displays, executable=hyprctl)
            logging.info("Restored saved layout")


def handle_display_setup_change(
    change: DisplaySetupChange,
    *,
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> SetupChangeRejection | None:
    setup = hyprland.read_display_setup(hyprctl)
    if session.profile_for(setup) is not None:
        return None
    session.named = None
    decision = decide_layout_after_setup_change(
        setup, files.read_default_layouts(layout_path), change
    )
    match decision:
        case ApplySettings(displays):
            hyprland.apply_event_layout(displays, executable=hyprctl)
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
    hyprctl: str,
    layout_path: Path,
) -> None:
    setup = hyprland.read_display_setup(hyprctl)
    defaults = files.read_default_layouts(layout_path)
    layout = repositioned_layout(setup, defaults, connector, position)
    hyprland.apply_displays(layout.configured_displays(setup), executable=hyprctl)
    files.write_default_layouts(layout_path, replace_layout(layout, defaults))


def state(
    *, session: ProfileSession, hyprctl: str, layout_path: Path
) -> tuple[tuple[Display, ...], tuple[str, ...], CustomLayoutKey | None]:
    setup = hyprland.read_display_setup(hyprctl)
    profile = session.profile_for(setup)
    displays = (
        profile.remember_disabled_settings(setup.displays)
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
    if not setup.displays:
        raise ValueError("No monitors connected")
    defaults = files.read_default_layouts(layout_path)
    default = find_layout(DefaultLayoutKey.KEY, setup.display_set, defaults)
    if isinstance(key, DefaultLayoutKey):
        if default is None:
            default = Layout.capture(key, setup.displays)
            files.write_default_layouts(layout_path, replace_layout(default, defaults))
            LOGGER.info("No saved Default; saved current monitor settings without changing them")
        else:
            LOGGER.info("Activating Default on %s monitors", len(setup.displays))
            hyprland.apply_displays(default.configured_displays(setup), executable=hyprctl)
        session.named = None
        return

    profile = _find_named(key, setup, layout_path)
    configured = profile.configured_displays(setup)
    LOGGER.info("Activating named layout %r on %s monitors", key.name, len(configured))
    if default is None:
        baseline = Layout.capture(DefaultLayoutKey.KEY, setup.displays)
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
    configured = layout.resolve(setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    defaults = files.read_default_layouts(layout_path)
    hyprland.apply_displays(configured.displays, executable=hyprctl)
    session.named = None
    default = Layout.capture(DefaultLayoutKey.KEY, configured.displays)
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
    configured = layout.resolve(setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    named_path = _named_layout_path(layout_path)
    named = files.read_named_layouts(named_path)
    if find_layout(layout.key, setup.display_set, named) is None:
        return ActiveProfileChanged()
    hyprland.apply_displays(configured.displays, executable=hyprctl)
    profile = Layout.capture(layout.key, configured.displays)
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
    layout.configured_displays(setup)
    if not layout.displays:
        raise ValueError("Connect a display before saving a named layout")
    named_path = _named_layout_path(layout_path)
    files.write_named_layouts(
        named_path, replace_layout(layout, files.read_named_layouts(named_path))
    )


def load_named(
    key: CustomLayoutKey,
    *,
    hyprctl: str,
    layout_path: Path,
) -> tuple[Display, ...]:
    setup = hyprland.read_display_setup(hyprctl)
    return _find_named(key, setup, layout_path).configured_displays(setup)


def _find_named(
    key: CustomLayoutKey, setup: DisplaySetup, layout_path: Path
) -> Layout[CustomLayoutKey]:
    layout = find_layout(
        key, setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    if layout is None:
        raise ValueError("Unknown layout for connected displays")
    return layout


def delete_named(
    key: CustomLayoutKey,
    *,
    session: ProfileSession,
    hyprctl: str,
    layout_path: Path,
) -> tuple[str, ...]:
    setup = hyprland.read_display_setup(hyprctl)
    active = session.profile_for(setup)
    if active is not None and active.key == key:
        raise ValueError("Switch away from the active profile before deleting it")
    display_set = setup.display_set
    named_path = _named_layout_path(layout_path)
    layouts = files.read_named_layouts(named_path)
    layout = find_layout(key, display_set, layouts)
    if layout is None:
        raise ValueError("Unknown layout for connected displays")
    remaining = [candidate for candidate in layouts if candidate is not layout]
    files.write_named_layouts(named_path, remaining)
    return layout_names(display_set, remaining)


def _named_layout_path(layout_path: Path) -> Path:
    return layout_path.with_name("named-layouts.json")
