import json
from pathlib import Path

import pytest
from pydantic import TypeAdapter

from hyprdisplay_daemon import ipc
from hyprdisplay_daemon.display.domain import Display
from hyprdisplay_daemon.layout.adapters import load_layout, named_layouts
from hyprdisplay_daemon.layout.domain import Layout


def change(display: Display, x: int) -> dict[str, object]:
    serialized = ipc.LAYOUTS.dump_python([Layout((display,))], mode="json")[0]["displays"][0]
    return {
        "connector": display.connector,
        "identity": serialized["identity"],
        "mode": serialized["settings"]["mode"],
        "x": x,
        "y": 0,
    }


def test_named_layouts_are_scoped_to_monitor_set(
    tmp_path: Path, display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HYPRDISPLAY_LAYOUT_PATH", str(tmp_path / "layouts.json"))
    connected = [display]
    monkeypatch.setattr(ipc, "load_displays", connected.copy)
    monkeypatch.setattr(ipc, "apply_displays", lambda _: None)
    ipc.dispatch({"action": "apply", "displays": [change(display, 25)]})
    assert load_layout(frozenset({display.identity})).displays[0].settings.position.x == 25
    assert ipc.dispatch({"action": "state"})["layouts"] == []
    ipc.dispatch({"action": "save", "name": "Desk", "displays": [change(display, 100)]})
    connected[:] = [other_display]
    assert ipc.dispatch({"action": "state"})["layouts"] == []
    with pytest.raises(ValueError, match="Unknown layout"):
        ipc.dispatch({"action": "load", "name": "Desk"})
    ipc.dispatch({"action": "save", "name": "Desk", "displays": [change(other_display, 200)]})
    assert ipc.dispatch({"action": "load", "name": "Desk"})[0]["x"] == 200
    assert ipc.dispatch({"action": "delete", "name": "Desk"}) == []
    connected[:] = [display]
    assert ipc.dispatch({"action": "state"})["layouts"] == ["Desk"]
    assert ipc.dispatch({"action": "load", "name": "Desk"})[0]["x"] == 100


def test_existing_named_layouts_survive_format_update(
    tmp_path: Path, display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HYPRDISPLAY_LAYOUT_PATH", str(tmp_path / "layouts.json"))
    legacy = TypeAdapter(dict[str, Layout]).dump_python({"Old": Layout((display,))}, mode="json")
    (tmp_path / "named-layouts.json").write_text(json.dumps(legacy))
    assert named_layouts()[0].layout == Layout((display,))
    monkeypatch.setattr(ipc, "load_displays", lambda: [other_display])
    ipc.dispatch({"action": "save", "name": "New", "displays": [change(other_display, 0)]})
    assert {item.name for item in named_layouts()} == {"Old", "New"}


def test_cannot_name_a_layout_without_displays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HYPRDISPLAY_LAYOUT_PATH", str(tmp_path / "layouts.json"))
    monkeypatch.setattr(ipc, "load_displays", list)
    with pytest.raises(ValueError, match="Connect a display"):
        ipc.dispatch({"action": "save", "name": "Empty", "displays": []})
    assert named_layouts() == []
