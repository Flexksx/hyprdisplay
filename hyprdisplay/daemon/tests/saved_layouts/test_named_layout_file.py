import json
from pathlib import Path

from core_model.display import Display
from core_model.layout import CustomLayoutKey, Layout
from daemon.layout import NamedLayoutFile


def test_named_layout_file_writes_only_key_and_configuration(
    tmp_path: Path, display: Display
) -> None:
    path = tmp_path / "named-layouts.json"
    files = NamedLayoutFile(path)
    named = Layout.capture(CustomLayoutKey("Desk"), (display,))

    files.write([named])

    entry = json.loads(path.read_text())[0]["layout"]["displays"][0]
    assert set(entry) == {"key", "settings", "enabled"}


def test_named_layout_file_round_trips_unicode(tmp_path: Path, display: Display) -> None:
    file = NamedLayoutFile(tmp_path / "named-layouts.json")
    named = Layout.capture(CustomLayoutKey("Écran"), (display,))

    file.write([named])

    assert file.read() == [named]
