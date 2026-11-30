from hyprdisplay_gui.layout_model import LayoutModel
from hyprdisplay_gui.layout_settings.controller import LayoutSettingsController
from hyprdisplay_gui.output_settings.controller import OutputSettingsController
from hyprdisplay_gui.outputs_canvas.controller import OutputsCanvasController


def display(connector: str, modes: list[str]) -> dict[str, object]:
    return {
        "connector": connector,
        "identity": {"serial": connector},
        "available_modes": modes,
        "settings": {
            "mode": modes[0],
            "position": {"x": 0, "y": 0},
            "scale": {"value": 1.0},
            "rotation": 0,
        },
        "enabled": True,
    }


def test_load_matches_displays_and_modes_when_order_changes() -> None:
    editor = LayoutModel()
    editor.refresh({"displays": [display("DP-1", ["a", "b"]), display("DP-2", ["c", "d"])]})
    editor.load(
        [
            {"connector": "DP-2", "x": 20, "y": 0, "mode": "d", "enabled": False},
            {"connector": "DP-1", "x": -10, "y": 0, "mode": "b", "enabled": True},
        ]
    )
    changes = editor.requested_displays()
    assert [(item["connector"], item["mode"], item["enabled"]) for item in changes] == [
        ("DP-1", "b", True),
        ("DP-2", "d", False),
    ]


def test_controllers_share_draft_and_apply_loaded_layout() -> None:
    calls = []
    monitor = display("DP-1", ["a", "b"])
    saved = [{"connector": "DP-1", "x": 300, "y": 20, "mode": "b", "enabled": True}]

    def request(action: str, **values: object) -> object:
        calls.append((action, values))
        if action == "state":
            return {"displays": [monitor], "layouts": ["Desk"]}
        if action == "load":
            return saved
        return None

    model = LayoutModel()
    layout = LayoutSettingsController(model, request)
    output = OutputSettingsController(model)
    canvas = OutputsCanvasController(model)
    assert layout.refresh() == ["Desk"]
    layout.load("Desk")
    assert model.changes[0]["x"] == 300
    assert [action for action, _ in calls] == ["state", "load"]
    output.set_scale(0, 1.5)
    output.set_rotation(0, 90)
    canvas.move(0, 400, 20)
    layout.apply()
    assert calls[-1][0] == "apply"
    assert calls[-1][1]["displays"][0]["scale"] == {"value": 1.5}
    assert calls[-1][1]["displays"][0]["rotation"] == 90
    assert calls[-1][1]["displays"][0]["x"] == 400
    assert calls[-1][1]["displays"][0]["mode"] == "b"
