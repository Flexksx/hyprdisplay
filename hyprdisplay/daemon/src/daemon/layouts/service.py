import logging
from dataclasses import dataclass
from pathlib import Path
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
from daemon.displays import hyprland
from daemon.layouts import files


@dataclass(frozen=True, slots=True)
class LayoutApplied:
    pass


type ApplyLayoutOutcome = LayoutApplied | ConnectedDisplaysChanged | UnsupportedDisplayMode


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
    hyprctl: str,
    layout_path: Path,
) -> SetupChangeRejection | None:
    setup = hyprland.read_display_setup(hyprctl)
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


def state(*, hyprctl: str, layout_path: Path) -> tuple[tuple[Display, ...], tuple[str, ...]]:
    setup = hyprland.read_display_setup(hyprctl)
    displays = layout_state(setup, files.read_default_layouts(layout_path))
    names = layout_names(
        setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    return displays, names


def apply(
    layout: Layout[DefaultLayoutKey],
    *,
    hyprctl: str,
    layout_path: Path,
) -> ApplyLayoutOutcome:
    setup = hyprland.read_display_setup(hyprctl)
    configured = layout.resolve(setup)
    if not isinstance(configured, DisplaySetup):
        return configured
    defaults = files.read_default_layouts(layout_path)
    hyprland.apply_displays(configured.displays, executable=hyprctl)
    default = Layout.capture(DefaultLayoutKey.KEY, configured.displays)
    files.write_default_layouts(layout_path, replace_layout(default, defaults))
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
    layout = find_layout(
        key, setup.display_set, files.read_named_layouts(_named_layout_path(layout_path))
    )
    if layout is None:
        raise ValueError("Unknown layout for connected displays")
    return layout.configured_displays(setup)


def delete_named(
    key: CustomLayoutKey,
    *,
    hyprctl: str,
    layout_path: Path,
) -> tuple[str, ...]:
    setup = hyprland.read_display_setup(hyprctl)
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
