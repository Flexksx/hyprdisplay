import json
from pathlib import Path

from core.display import Display
from core.layout import ConnectedDisplays
from core.saved_layouts import NamedLayout
from daemon.saved_layouts import NamedLayoutFile


def test_named_layout_file_writes_only_key_and_configuration(
    tmp_path: Path, display: Display
) -> None:
    path = tmp_path / "named-layouts.json"
    files = NamedLayoutFile(path)
    named = NamedLayout("Desk", ConnectedDisplays.from_displays((display,)).capture_layout())

    files.write([named])

    entry = json.loads(path.read_text())[0]["layout"]["displays"][0]
    assert set(entry) == {"key", "settings", "enabled"}


def test_named_layout_file_round_trips_unicode(tmp_path: Path, display: Display) -> None:
    file = NamedLayoutFile(tmp_path / "named-layouts.json")
    named = NamedLayout("Écran", ConnectedDisplays.from_displays((display,)).capture_layout())

    file.write([named])

    assert file.read() == [named]
