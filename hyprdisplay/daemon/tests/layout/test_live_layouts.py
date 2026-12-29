from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from core_model.display import (
    Display,
    DisplaySet,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
    disable_display,
    display_set_from_displays,
)
from core_model.layout import (
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    Layout,
    NoConnectedDisplays,
    capture_layout,
)
from daemon.displays import hyprland
from daemon.layouts.files import (
    read_default_layouts,
    write_default_layouts,
    write_named_layouts,
)
from daemon.layouts.service import (
    ActiveLayoutChanged,
    LayoutActivated,
    LayoutApplied,
    LayoutSession,
    NamedLayoutNotFound,
    activate,
    apply,
    initialize,
    reposition,
)


def test_apply_rejects_replaced_display_before_running_effects(
    display: Display,
    other_display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    layout_path = tmp_path / "layouts.json"
    requested = Layout(DefaultLayoutKey.KEY, ((other_display.key, display.settings),))

    outcome = apply(
        requested,
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=layout_path,
    )

    assert outcome == ConnectedDisplaysChanged()
    assert applied == []
    assert read_default_layouts(layout_path) == []


def test_apply_can_disable_all_displays(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    layout_path = tmp_path / "layouts.json"
    requested = capture_layout(DefaultLayoutKey.KEY, (disable_display(display),))

    outcome = apply(
        requested,
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=layout_path,
    )

    assert outcome == LayoutApplied()
    assert applied == [(disable_display(display),)]
    assert read_default_layouts(layout_path) == [requested]


def test_apply_rejects_unsupported_mode_before_running_effects(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    layout_path = tmp_path / "layouts.json"
    mode = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=mode)
    requested = Layout(DefaultLayoutKey.KEY, ((display.key, settings),))

    outcome = apply(
        requested,
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=layout_path,
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []
    assert read_default_layouts(layout_path) == []


def test_reposition_does_not_remember_a_layout_the_compositor_rejects(
    display: Display,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    def reject(_displays: tuple[Display, ...], *, executable: str) -> None:
        raise RuntimeError("Monitor vanished")

    remembered = capture_layout(DefaultLayoutKey.KEY, (display,))
    record_display_changes((display,))
    monkeypatch.setattr(hyprland, "apply_displays", reject)
    layout_path = tmp_path / "layouts.json"
    write_default_layouts(layout_path, [remembered])

    with pytest.raises(RuntimeError, match="Monitor vanished"):
        reposition(
            display.connector,
            Position(100, 0),
            hyprctl="hyprctl",
            layout_path=layout_path,
        )

    assert read_default_layouts(layout_path) == [remembered]


def test_apply_leaves_displays_untouched_when_remembered_layouts_cannot_be_read(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    layout_path = tmp_path / "layouts.json"
    layout_path.mkdir()
    requested = capture_layout(DefaultLayoutKey.KEY, (disable_display(display),))

    with pytest.raises(IsADirectoryError):
        apply(
            requested,
            session=LayoutSession(),
            hyprctl="hyprctl",
            layout_path=layout_path,
        )

    assert applied == []
    assert layout_path.is_dir()


def test_startup_keeps_live_settings_when_saved_mode_is_unavailable(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    mode = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    saved = Layout(DefaultLayoutKey.KEY, ((display.key, replace(display.settings, mode=mode)),))
    path = tmp_path / "layouts.json"
    write_default_layouts(path, [saved])

    initialize(hyprctl="hyprctl", layout_path=path)

    assert applied == []
    assert read_default_layouts(path) == [saved]


def test_default_edit_rejects_a_newly_active_named_layout(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    named = capture_layout(CustomLayoutKey("Work"), (display,))
    session = LayoutSession(named)

    outcome = apply(
        capture_layout(DefaultLayoutKey.KEY, (display,)),
        session=session,
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == ActiveLayoutChanged()
    assert session.named == named
    assert applied == []


def test_activate_rejects_replaced_displays_before_running_effects(
    display: Display,
    other_display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))

    outcome = activate(
        DefaultLayoutKey.KEY,
        display_set=display_set_from_displays((other_display,)),
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == ConnectedDisplaysChanged()
    assert applied == []


def test_activate_without_displays_returns_no_connected_displays(
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes(())

    outcome = activate(
        DefaultLayoutKey.KEY,
        display_set=DisplaySet(frozenset()),
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == NoConnectedDisplays()
    assert applied == []


def test_activate_unknown_layout_returns_not_found_without_effects(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    key = CustomLayoutKey("Missing")

    outcome = activate(
        key,
        display_set=display_set_from_displays((display,)),
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == NamedLayoutNotFound(key)
    assert applied == []


def test_activate_named_layout_applies_and_remembers_it(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    key = CustomLayoutKey("Work")
    named = capture_layout(key, (disable_display(display),))
    layout_path = tmp_path / "layouts.json"
    write_named_layouts(tmp_path / "named-layouts.json", [named])
    session = LayoutSession()

    outcome = activate(
        key,
        display_set=display_set_from_displays((display,)),
        session=session,
        hyprctl="hyprctl",
        layout_path=layout_path,
    )

    assert outcome == LayoutActivated()
    assert applied == [(disable_display(display),)]
    assert session.named == named


def test_activate_rejects_unsupported_saved_mode_before_running_effects(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    key = CustomLayoutKey("Bad")
    mode = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    named = Layout(key, ((display.key, replace(display.settings, mode=mode)),))
    write_named_layouts(tmp_path / "named-layouts.json", [named])

    outcome = activate(
        key,
        display_set=display_set_from_displays((display,)),
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []
