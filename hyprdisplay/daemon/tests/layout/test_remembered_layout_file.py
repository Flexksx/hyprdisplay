from pathlib import Path

from core_model.display import Display, disable_display
from core_model.layout import DefaultLayoutKey, capture_layout
from daemon.layouts.files import read_default_layouts, write_default_layouts


def test_remembered_layout_file_preserves_disabled_display_settings(
    tmp_path: Path, display: Display
) -> None:
    path = tmp_path / "layouts.json"
    layout = capture_layout(DefaultLayoutKey.KEY, (disable_display(display),))

    write_default_layouts(path, [layout])

    assert read_default_layouts(path) == [layout]
