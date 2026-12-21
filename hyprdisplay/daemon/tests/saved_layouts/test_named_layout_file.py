from pathlib import Path

from pydantic import TypeAdapter

from core.display import Display
from core.layout import Layout
from core.saved_layouts import NamedLayout
from daemon.saved_layouts import NamedLayoutFile


def test_legacy_named_layouts_survive_rewrite(
    tmp_path: Path, display: Display, other_display: Display
) -> None:
    path = tmp_path / "named-layouts.json"
    files = NamedLayoutFile(path)
    legacy = Layout((display,))
    path.write_bytes(TypeAdapter(dict[str, Layout]).dump_json({"Old": legacy, "Empty": Layout(())}))
    new = NamedLayout("New", Layout((other_display,)))

    files.write([*files.read(), new])

    assert files.read() == [NamedLayout("Old", legacy), NamedLayout("Empty", Layout(())), new]


def test_named_layout_file_round_trips_unicode(tmp_path: Path, display: Display) -> None:
    file = NamedLayoutFile(tmp_path / "named-layouts.json")
    named = NamedLayout("Écran", Layout((display,)))

    file.write([named])

    assert file.read() == [named]
