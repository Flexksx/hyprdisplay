from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest

from core_model.display import (
    Display,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
    disable_display,
)
from core_model.layout import (
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    Layout,
    capture_layout,
)
from daemon.displays import hyprland
from daemon.layouts.files import read_default_layouts, write_default_layouts
from daemon.layouts.service import (
    ActiveProfileChanged,
    LayoutApplied,
    ProfileSession,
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
        session=ProfileSession(),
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
        session=ProfileSession(),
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
        session=ProfileSession(),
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
            session=ProfileSession(),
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


def test_default_edit_rejects_a_newly_active_named_profile(
    display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes((display,))
    named = capture_layout(CustomLayoutKey("Work"), (display,))
    session = ProfileSession(named)

    outcome = apply(
        capture_layout(DefaultLayoutKey.KEY, (display,)),
        session=session,
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert outcome == ActiveProfileChanged()
    assert session.named == named
    assert applied == []
