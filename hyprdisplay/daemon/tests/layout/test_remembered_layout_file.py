import json
from dataclasses import asdict, replace
from pathlib import Path

from core.display import Display
from daemon.layout import RememberedLayoutFile


def test_read_recent_keeps_valid_snapshots_alongside_duplicate_identities(
    tmp_path: Path, display: Display, other_display: Display
) -> None:
    path = tmp_path / "layouts.json"
    duplicate = replace(display, connector="DP-2")
    older = {"displays": [asdict(display), asdict(duplicate)]}
    valid = {"displays": [asdict(other_display)]}
    path.write_text(json.dumps([older, valid]), encoding="utf-8")

    layouts = RememberedLayoutFile(path).read()

    assert [layout.displays for layout in layouts] == [(display, duplicate), (other_display,)]
