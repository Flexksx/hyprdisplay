import json
import socket

from conftest import DisplaySystem, monitor


def request(system: DisplaySystem, action: str, **values: object) -> dict:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(str(system.sockets / "hyprdisplay.sock"))
        connection.sendall((json.dumps({"action": action, **values}) + "\n").encode())
        return json.loads(connection.makefile(encoding="utf-8").readline())


def test_named_layouts_and_mode_changes(display_system: DisplaySystem) -> None:
    system = display_system
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC server")
    system.connect(monitor("DP-1", "one"))
    system.wait_for(lambda: len(system.monitors()) == 1, "monitor")
    state = request(system, "state")["result"]
    assert state["displays"][0]["connector"] == "DP-1"
    display = state["displays"][0]
    first = [
        {
            "connector": "DP-1",
            "identity": display["identity"],
            "x": 120,
            "y": -50,
            "mode": display["available_modes"][0],
        }
    ]
    second = [
        {
            "connector": "DP-1",
            "identity": display["identity"],
            "x": 500,
            "y": 0,
            "mode": display["available_modes"][1],
        }
    ]
    assert request(system, "save", name="Desk", displays=first) == {"result": None}
    assert request(system, "save", name="Work", displays=second) == {"result": None}
    assert request(system, "state")["result"]["layouts"] == ["Desk", "Work"]
    assert request(system, "load", name="Desk")["result"] == [
        {"connector": "DP-1", "x": 120, "y": -50, "mode": 0}
    ]
    assert request(system, "apply", displays=first) == {"result": None}
    actual = system.monitors()[0]
    assert (actual.x, actual.y, actual.width) == (120, -50, 1920)
    assert "error" in request(
        system,
        "apply",
        displays=[first[0] | {"identity": {"make": "other", "model": "", "serial": ""}}],
    )
    assert "error" in request(system, "apply", displays=[])
    system.stop_daemon()
    system.start_daemon()
    system.wait_for((system.sockets / "hyprdisplay.sock").exists, "IPC restart")
    assert request(system, "load", name="Work")["result"] == [
        {"connector": "DP-1", "x": 500, "y": 0, "mode": 1}
    ]
