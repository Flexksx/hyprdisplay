from collections.abc import Callable
from pathlib import Path

import pytest

from core_model.display import Display
from core_model.layout import CustomLayoutKey, Layout, capture_layout
from daemon.layouts.files import read_named_layouts, write_named_layouts
from daemon.layouts.service import ProfileSession, delete_named, save_named


def test_named_layout_deletion_only_affects_the_connected_monitor_set(
    display: Display,
    other_display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    key = CustomLayoutKey("Desk")
    other_desk = capture_layout(key, (other_display,))
    record_display_changes((display,))
    named_path = tmp_path / "named-layouts.json"
    write_named_layouts(named_path, [capture_layout(key, (display,)), other_desk])

    names = delete_named(
        key,
        session=ProfileSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert names == ()
    assert read_named_layouts(named_path) == [other_desk]


def test_save_rejects_a_named_layout_without_displays(
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    record_display_changes(())
    named_path = tmp_path / "named-layouts.json"

    with pytest.raises(ValueError, match="Connect a display"):
        save_named(
            Layout(CustomLayoutKey("Empty"), ()),
            hyprctl="hyprctl",
            layout_path=tmp_path / "layouts.json",
        )

    assert read_named_layouts(named_path) == []
