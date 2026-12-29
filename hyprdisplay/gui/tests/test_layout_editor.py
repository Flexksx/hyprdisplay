import pytest

from core_model import DisplayScale
from gui.layout_editor import LayoutModel, NotLoaded, Selected, Unselected
from gui.layout_settings.controller import LayoutSettingsController, Profiles
from gui.output_settings.controller import OutputSettingsController
from gui.outputs_canvas.controller import OutputsCanvasController


def display(connector: str, modes: list[str]) -> dict[str, object]:
    return {
        "connector": connector,
        "key": {"serial": connector},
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
            {
                "connector": "DP-2",
                "x": 20,
                "y": 0,
                "mode": "d",
                "enabled": False,
                "scale": {"value": 1.0},
                "rotation": 0,
            },
            {
                "connector": "DP-1",
                "x": -10,
                "y": 0,
                "mode": "b",
                "enabled": True,
                "scale": {"value": 1.0},
                "rotation": 0,
            },
        ]
    )
    changes = editor.requested_displays()
    assert [(item["key"], item["mode"], item["enabled"]) for item in changes] == [
        ({"serial": "DP-1"}, "b", True),
        ({"serial": "DP-2"}, "d", False),
    ]


def test_controllers_share_draft_and_apply_loaded_layout() -> None:
    calls = []
    monitor = display("DP-1", ["a", "b"])
    saved = [
        {
            "connector": "DP-1",
            "x": 300,
            "y": 20,
            "mode": "b",
            "enabled": True,
            "scale": {"value": 1.0},
            "rotation": 0,
        }
    ]

    def request(action: str, **values: object) -> object:
        calls.append((action, values))
        if action == "state":
            return {"displays": [monitor], "layouts": ["Desk"], "active_profile": None}
        if action == "load":
            return saved
        return None

    model = LayoutModel()
    layout = LayoutSettingsController(model, request)
    output = OutputSettingsController(model)
    canvas = OutputsCanvasController(model)
    assert layout.refresh() == Profiles(["Desk"], None)
    layout.load("Desk")
    assert model.drafts[0].change.x == 300
    assert calls == [("state", {}), ("load", {"name": "Desk", "keys": [monitor["key"]]})]
    output.set_scale(0, 1.5)
    output.set_rotation(0, 90)
    canvas.move(0, 400, 20)
    layout.apply()
    assert calls[-1][0] == "apply"
    assert calls[-1][1]["displays"][0]["scale"] == {"value": 1.5}
    assert calls[-1][1]["displays"][0]["rotation"] == 90
    assert calls[-1][1]["displays"][0]["x"] == 400
    assert calls[-1][1]["displays"][0]["mode"] == "b"


def test_refresh_clears_selection_when_displays_change() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    OutputsCanvasController(model).select(0)
    model.refresh({"displays": []})
    assert model.selected is None
    assert model.drafts == ()


@pytest.mark.parametrize("advertised", [[], ["b"]])
def test_refresh_keeps_current_mode_outside_the_advertised_choices(advertised: list[str]) -> None:
    model = LayoutModel()
    monitor = display("DP-1", ["a"]) | {"available_modes": advertised}

    model.refresh({"displays": [monitor]})

    assert model.drafts[0].change.mode is None
    assert model.requested_displays()[0]["mode"] == "a"
    assert model.drafts[0].display["available_modes"] == advertised


def test_failed_load_keeps_all_existing_drafts() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"]), display("DP-2", ["b"])]})
    with pytest.raises(ValueError, match="Display modes have changed"):
        model.load(
            [
                {
                    "connector": "DP-1",
                    "mode": "a",
                    "x": 100,
                    "y": 0,
                    "enabled": True,
                    "scale": {"value": 1.0},
                    "rotation": 0,
                },
                {"connector": "DP-2", "mode": "missing", "x": 200},
            ]
        )
    assert [draft.change.x for draft in model.drafts] == [0, 0]


def test_load_rejects_duplicate_connectors() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    with pytest.raises(ValueError, match="Display list has changed"):
        model.load([{"connector": "DP-1"}, {"connector": "DP-1"}])


@pytest.mark.parametrize("index", [-1, 1])
def test_selection_rejects_missing_displays(index: int) -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    with pytest.raises(ValueError, match="Selected display"):
        model.select(index)
    assert model.selected is None


@pytest.mark.parametrize("mode", [-1, 1])
def test_output_rejects_unavailable_mode(mode: int) -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    with pytest.raises(ValueError, match="mode"):
        OutputSettingsController(model).select_mode(0, mode)
    assert model.drafts[0].change.mode == 0


@pytest.mark.parametrize("scale", [0, -1, float("nan"), float("inf")])
def test_output_rejects_invalid_scale(scale: float) -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    with pytest.raises(ValueError, match="Scale"):
        OutputSettingsController(model).set_scale(0, scale)
    assert model.drafts[0].change.scale == DisplayScale(1.0)


def test_output_rejects_invalid_rotation() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    with pytest.raises(ValueError, match="Rotation"):
        OutputSettingsController(model).set_rotation(0, 45)
    assert model.drafts[0].change.rotation == 0


def test_refresh_rejects_incomplete_response_without_replacing_draft() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    model.select(0)
    controller = LayoutSettingsController(model, lambda _: {"displays": []})
    with pytest.raises(KeyError):
        controller.refresh()
    assert model.selected == 0
    assert model.drafts[0].display["connector"] == "DP-1"


def test_editor_states_follow_selection_and_refresh() -> None:
    model = LayoutModel()
    assert isinstance(model.state, NotLoaded)
    model.refresh({"displays": [display("DP-1", ["a"])]})
    assert isinstance(model.state, Unselected)
    model.select(0)
    assert isinstance(model.state, Selected)
    assert model.state.index == 0
    model.select(None)
    assert isinstance(model.state, Unselected)
    model.refresh({"displays": []})
    assert isinstance(model.state, Unselected)
    assert model.state.drafts == ()


def test_selected_state_rejects_invalid_index() -> None:
    with pytest.raises(ValueError, match="Selected display"):
        Selected((), 0)


def test_loading_rejects_invalid_scale_without_changing_state() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    model.select(0)
    previous = model.state
    with pytest.raises(ValueError, match="Scale"):
        model.load(
            [
                {
                    "connector": "DP-1",
                    "mode": "a",
                    "x": 0,
                    "y": 0,
                    "enabled": True,
                    "scale": {"value": 0},
                    "rotation": 0,
                }
            ]
        )
    assert model.state is previous


def test_load_preserves_valid_selection() -> None:
    model = LayoutModel()
    model.refresh({"displays": [display("DP-1", ["a"])]})
    model.select(0)
    model.load(
        [
            {
                "connector": "DP-1",
                "mode": "a",
                "x": 2,
                "y": 3,
                "enabled": True,
                "scale": {"value": 2},
                "rotation": 90,
            }
        ]
    )
    assert isinstance(model.state, Selected)
    assert model.state.index == 0
    assert model.drafts[0].change.scale == DisplayScale(2)
    assert model.requested_displays()[0]["scale"] == {"value": 2}
