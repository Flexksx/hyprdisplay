from pathlib import Path

from core_model.display import Display
from core_model.layout import DefaultLayoutKey, Layout
from daemon.layouts.files import read_default_layouts, write_default_layouts


def test_remembered_layout_file_preserves_disabled_display_settings(
    tmp_path: Path, display: Display
) -> None:
    path = tmp_path / "layouts.json"
    layout = Layout.capture(DefaultLayoutKey.KEY, (display.disable(),))

    write_default_layouts(path, [layout])

    assert read_default_layouts(path) == [layout]
