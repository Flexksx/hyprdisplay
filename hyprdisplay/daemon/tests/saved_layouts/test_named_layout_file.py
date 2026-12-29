import json
from pathlib import Path

from core_model.display import Display
from core_model.layout import CustomLayoutKey, capture_layout
from daemon.layouts.files import read_named_layouts, write_named_layouts


def test_named_layout_file_writes_only_key_and_configuration(
    tmp_path: Path, display: Display
) -> None:
    path = tmp_path / "named-layouts.json"
    named = capture_layout(CustomLayoutKey("Desk"), (display,))

    write_named_layouts(path, [named])

    entry = json.loads(path.read_text())[0]["layout"]["displays"][0]
    assert set(entry) == {"key", "settings", "enabled"}
    assert "enabled" not in entry["settings"]
    assert entry["settings"]["mode"] == {
        "width": {"value": 1920},
        "height": {"value": 1080},
        "refresh_rate": {"hertz": 60},
    }


def test_named_layout_file_round_trips_unicode(tmp_path: Path, display: Display) -> None:
    path = tmp_path / "named-layouts.json"
    named = capture_layout(CustomLayoutKey("Écran"), (display,))

    write_named_layouts(path, [named])

    assert read_named_layouts(path) == [named]
