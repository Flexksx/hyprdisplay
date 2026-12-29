import json
import socket
from typing import Any

import pytest
from conftest import DisplaySystem, monitor


def request(system: DisplaySystem, action: str, **values: object) -> dict[str, Any]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(str(system.sockets / "hyprdisplay.sock"))
        connection.sendall((json.dumps({"action": action, **values}) + "\n").encode())
        return json.loads(connection.makefile(encoding="utf-8").readline())


def test_layouts_switch_without_replacing_the_default_and_reset_on_reconnect_or_restart(
    mock_system: DisplaySystem,
) -> None:
    system = mock_system
    main = monitor("DP-1", "main")
    secondary = monitor("DP-2", "secondary").model_copy(update={"x": 1920})
    system.connect(main)
    system.connect(secondary)
    system.start_daemon()
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC server")
    displays = request(system, "state")["result"]["displays"]
    keys = [display["key"] for display in displays]
    arrangement = [
        {
            "key": display["key"],
            "x": display["settings"]["position"]["x"],
            "y": 0,
            "mode": display["available_modes"][0],
            "enabled": display["connector"] == "DP-1",
            "scale": {"value": 1.0},
            "rotation": 0,
        }
        for display in displays
    ]
    assert request(system, "save", name="Gaming", displays=arrangement) == {"result": ["Gaming"]}

    assert request(system, "activate", name="Gaming", keys=keys[:1]) == {
        "code": "connected_displays_changed",
        "error": "Connected displays have changed; refresh and try again",
    }
    assert request(system, "activate", name="Gaming", keys=keys) == {"result": None}
    state = request(system, "state")["result"]
    assert state["active_layout"] == "Gaming"
    assert {d.name: d.disabled for d in system.monitors()} == {"DP-1": False, "DP-2": True}
    edited = [
        placement | {"x": 120} if placement["enabled"] else placement for placement in arrangement
    ]
    assert request(system, "apply_named", name="Gaming", displays=edited) == {"result": None}
    assert request(system, "state")["result"]["active_layout"] == "Gaming"
    assert next(m for m in system.monitors() if m.name == "DP-1").x == 120
    assert request(system, "activate", name=None, keys=keys) == {"result": None}
    assert request(system, "apply_named", name="Gaming", displays=edited) == {
        "code": "active_layout_changed",
        "error": "The active layout has changed; refresh and try again",
    }
    assert next(m for m in system.monitors() if m.name == "DP-1").x == 0
    assert sorted((d.name, d.width, d.disabled) for d in system.monitors()) == [
        ("DP-1", 1920, False),
        ("DP-2", 1920, False),
    ]

    assert request(system, "activate", name="Gaming", keys=keys) == {"result": None}
    assert next(m for m in system.monitors() if m.name == "DP-1").x == 120
    system.disconnect("DP-2")
    system.wait_for(
        lambda: request(system, "state")["result"]["active_layout"] is None,
        "Default on the remaining monitors",
    )
    system.connect(secondary)
    system.wait_for(
        lambda: (
            sorted((d.name, d.width, d.disabled) for d in system.monitors())
            == [("DP-1", 1920, False), ("DP-2", 1920, False)]
        ),
        "Default restored on reconnect",
    )
    assert request(system, "state")["result"]["active_layout"] is None

    assert request(system, "activate", name="Gaming", keys=keys) == {"result": None}
    system.stop_daemon()
    system.start_daemon()
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC restart")
    assert request(system, "state")["result"]["active_layout"] is None
    assert sorted((d.name, d.width, d.disabled) for d in system.monitors()) == [
        ("DP-1", 1920, False),
        ("DP-2", 1920, False),
    ]


def test_named_layouts_and_mode_changes(display_system: DisplaySystem) -> None:
    system = display_system
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC server")
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: len(system.monitors()) == 1, "monitor")
    state = request(system, "state")["result"]
    assert state["displays"][0]["connector"] == "DP-1"
    display = state["displays"][0]
    assert [mode["width"]["value"] for mode in display["available_modes"]] == [2560, 1920]
    first = [
        {
            "key": display["key"],
            "x": 120,
            "y": -50,
            "mode": display["available_modes"][1],
            "enabled": True,
            "scale": {"value": 1.0},
            "rotation": 0,
        }
    ]
    second = [
        {
            "key": display["key"],
            "x": 500,
            "y": 0,
            "mode": display["available_modes"][0],
            "enabled": True,
            "scale": {"value": 1.0},
            "rotation": 0,
        }
    ]
    assert request(system, "save", name="Desk", displays=first) == {"result": ["Desk"]}
    assert request(system, "save", name="Work", displays=second) == {"result": ["Desk", "Work"]}
    assert request(system, "state")["result"]["layouts"] == ["Desk", "Work"]
    assert request(system, "delete", name="Work") == {"result": ["Desk"]}
    assert "error" in request(system, "delete", name="Work")
    assert request(system, "save", name="Work", displays=second) == {"result": ["Desk", "Work"]}
    assert request(system, "load", name="Desk")["result"] == [
        {
            "key": display["key"],
            "connector": "DP-1",
            "x": 120,
            "y": -50,
            "mode": first[0]["mode"],
            "enabled": True,
            "scale": {"value": 1.0},
            "rotation": 0,
        }
    ]
    assert request(system, "apply", displays=first) == {"result": None}
    actual = system.monitors()[0]
    assert (actual.x, actual.y, actual.width) == (120, -50, 1920)
    assert request(
        system,
        "apply",
        displays=[first[0] | {"key": {"make": "other", "model": "", "serial": ""}}],
    ) == {
        "code": "connected_displays_changed",
        "error": "Connected displays have changed; refresh and try again",
    }
    assert "error" in request(system, "apply", displays=[])
    assert request(system, "delete", name="Desk") == {"result": ["Work"]}
    system.stop_daemon()
    system.start_daemon()
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC restart")
    assert request(system, "state")["result"]["layouts"] == ["Work"]
    assert request(system, "load", name="Work")["result"] == [
        {
            "key": display["key"],
            "connector": "DP-1",
            "x": 500,
            "y": 0,
            "mode": second[0]["mode"],
            "enabled": True,
            "scale": {"value": 1.0},
            "rotation": 0,
        }
    ]


def test_current_refresh_rate_matches_rounded_mode(mock_system: DisplaySystem) -> None:
    system = mock_system
    display = monitor("DP-1", "one").model_copy(
        update={
            "refresh_rate": 143.912,
            "available_modes": [
                "1920x1080@60Hz",
                "2560x1440@60Hz",
                "1920x1080@143.91Hz",
                "2560x1440@144Hz",
            ],
        }
    )
    system.connect(display)
    try:
        system.start_daemon()
        system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC server")
        state = request(system, "state")["result"]["displays"][0]
        assert state["settings"]["mode"] in state["available_modes"]
        assert state["settings"]["mode"]["refresh_rate"]["hertz"] == 143.91
        assert [
            (mode["width"]["value"], mode["refresh_rate"]["hertz"])
            for mode in state["available_modes"]
        ] == [(2560, 144), (2560, 60), (1920, 143.91), (1920, 60)]
    finally:
        system.stop_daemon()


def test_reconnect_restores_the_default_instead_of_a_named_layout(
    display_system: DisplaySystem,
) -> None:
    system = display_system
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: system.monitors()[0].width == 2560, "first monitor layout")
    system.reposition("DP-1", 300, 120)
    display = request(system, "state")["result"]["displays"][0]
    arrangement = {
        "key": display["key"],
        "x": 900,
        "y": 0,
        "mode": display["settings"]["mode"],
        "enabled": True,
        "scale": {"value": 1.0},
        "rotation": 0,
    }
    assert request(system, "save", name="Gaming", displays=[arrangement]) == {"result": ["Gaming"]}
    system.disconnect("DP-1")

    system.connect(monitor("DP-3", "one"))

    system.wait_for(
        lambda: (system.monitors()[0].x, system.monitors()[0].y) == (300, 120),
        "default layout restored on the new connector",
    )


def test_apply_disable_and_reload_layout(display_system: DisplaySystem) -> None:
    system = display_system
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: system.monitors()[0].width == 2560, "first monitor")
    system.connect(monitor("DP-2", "two"))
    system.wait_for(
        lambda: len(system.monitors()) == 2 and system.monitors()[1].x == 2560, "second monitor"
    )
    displays = request(system, "state")["result"]["displays"]
    changes = [
        {
            "key": d["key"],
            "mode": d["settings"]["mode"],
            "x": d["settings"]["position"]["x"],
            "y": d["settings"]["position"]["y"],
            "enabled": d["connector"] == "DP-1",
            "scale": d["settings"]["scale"],
            "rotation": d["settings"]["rotation"],
        }
        for d in displays
    ]
    changes[1]["x"] = 4000
    changes[1]["y"] = 200
    assert request(system, "save", name="One screen", displays=changes) == {
        "result": ["One screen"]
    }
    assert request(system, "apply", displays=changes) == {"result": None}
    assert [item.disabled for item in system.monitors()] == [False, True]
    state = request(system, "state")["result"]["displays"]
    assert state[1]["settings"]["position"] == {"x": 4000, "y": 200}
    changes[1]["enabled"] = True
    assert request(system, "apply", displays=changes) == {"result": None}
    assert not system.monitors()[1].disabled
    loaded = request(system, "load", name="One screen")["result"]
    assert [item["enabled"] for item in loaded] == [True, False]
    display_keys = {item["connector"]: item["key"] for item in displays}
    restored = [
        {key: value for key, value in item.items() if key != "connector"}
        | {"key": display_keys[item["connector"]]}
        for item in loaded
    ]
    assert request(system, "apply", displays=restored) == {"result": None}
    assert system.monitors()[1].disabled
    for item in changes:
        item["enabled"] = False
    assert request(system, "apply", displays=changes) == {"result": None}
    assert [item.disabled for item in system.monitors()] == [True, True]


def test_apply_and_restore_scale_and_rotation(display_system: DisplaySystem) -> None:
    system = display_system
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: system.monitors()[0].width == 2560, "monitor layout")
    display = request(system, "state")["result"]["displays"][0]
    change = {
        "key": display["key"],
        "mode": display["available_modes"][0],
        "x": 0,
        "y": 0,
        "enabled": True,
        "scale": {"value": 1.5},
        "rotation": 90,
    }
    assert request(system, "save", name="Portrait", displays=[change]) == {"result": ["Portrait"]}
    assert request(system, "apply", displays=[change]) == {"result": None}
    actual = system.monitors()[0]
    assert (actual.scale, actual.transform) == (1.5, 3)
    saved = request(system, "load", name="Portrait")["result"][0]
    assert saved["scale"] == {"value": 1.5}
    assert saved["rotation"] == 90


@pytest.mark.parametrize("field", ["enabled", "scale", "rotation"])
def test_apply_rejects_incomplete_display_settings(
    display_system: DisplaySystem, field: str
) -> None:
    system = display_system
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: system.monitors()[0].width == 2560, "monitor layout")
    display = request(system, "state")["result"]["displays"][0]
    change = {
        "key": display["key"],
        "mode": display["settings"]["mode"],
        "x": 120,
        "y": 0,
        "enabled": True,
        "scale": {"value": 1.0},
        "rotation": 0,
    }
    del change[field]

    response = request(system, "apply", displays=[change])

    assert f"0.{field}\n  Field required" in response.get("error", "")
    assert system.monitors()[0].x == 0
