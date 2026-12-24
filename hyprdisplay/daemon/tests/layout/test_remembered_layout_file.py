from pathlib import Path

from core.display import Display
from core.layout import Layout, LayoutDisplay
from daemon.layout import RememberedLayoutFile


def test_remembered_layout_file_preserves_disabled_display_settings(
    tmp_path: Path, display: Display
) -> None:
    file = RememberedLayoutFile(tmp_path / "layouts.json")
    layout = Layout((LayoutDisplay(display.key, display.settings, False),))

    file.write([layout])

    assert file.read() == [layout]
