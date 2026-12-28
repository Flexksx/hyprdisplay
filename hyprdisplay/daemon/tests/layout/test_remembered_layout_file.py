from pathlib import Path

from core_model.display import Display
from core_model.layout import DefaultLayoutKey, Layout
from daemon.layout import RememberedLayoutFile


def test_remembered_layout_file_preserves_disabled_display_settings(
    tmp_path: Path, display: Display
) -> None:
    file = RememberedLayoutFile(tmp_path / "layouts.json")
    layout = Layout.capture(DefaultLayoutKey.KEY, (display.disable(),))

    file.write([layout])

    assert file.read() == [layout]
