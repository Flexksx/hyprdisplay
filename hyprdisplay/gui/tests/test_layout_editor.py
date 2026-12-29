from dataclasses import replace

import pytest
from helpers import FakeSender, display, mode, state_reply

from core_model import DisplayScale, Rotation
from core_model.display import Display
from core_model.layout import CustomLayoutKey
from gui.layout_editor import (
    DisplayChange,
    DisplayDraft,
    Editing,
    LayoutModel,
    NamedTarget,
    NoDisplays,
    NonEmptyDrafts,
    Selected,
    Unselected,
    load_state,
    move_selected,
    select,
)
from gui.layout_settings.controller import (
    Accepted,
    ActiveLayoutDeletion,
    ConnectedDisplaysChanged,
    LayoutSettingsController,
    NamedLayoutNotFound,
    RequestError,
    UnsupportedDisplayMode,
)
from gui.output_settings.controller import OutputSettingsController
from gui.outputs_canvas.controller import OutputsCanvasController
from protocol import (
    Acknowledgement,
    ActivateRequest,
    ApplyNamedRequest,
    ApplyRequest,
    DeleteRequest,
    Failure,
    FailureCode,
    LayoutNamesReply,
    MonitorPlacementPayload,
    SaveRequest,
    StateRequest,
)


def selected_state(monitor: Display) -> LayoutModel:
    model = LayoutModel()
    model.state = load_state((monitor,), (), None)
    OutputsCanvasController(model).select(0)
    return model


def test_draft_from_display_keeps_live_settings_and_clean_baseline() -> None:
    live = mode(1920, 1080, 60)
    advertised = mode(2560, 1440, 120)
    monitor = display(
        "DP-1",
        modes=(advertised,),
        live_mode=live,
        x=100,
        y=20,
        scale=1.5,
        rotation=Rotation.CLOCKWISE_90,
        enabled=False,
    )

    state = load_state((monitor,), (CustomLayoutKey("Desk"),), CustomLayoutKey("Desk"))

    assert isinstance(state, Editing)
    assert state.target == NamedTarget(CustomLayoutKey("Desk"))
    assert state.layouts == (CustomLayoutKey("Desk"),)
    assert state.drafts.items[0].change == DisplayChange(
        x=100,
        y=20,
        mode=live,
        enabled=False,
        scale=DisplayScale(1.5),
        rotation=Rotation.CLOCKWISE_90,
    )
    assert state.baseline == state.drafts
    assert not state.dirty
    assert isinstance(state.selection, Unselected)
    assert state.display_keys == (monitor.key,)


def test_load_state_without_displays_returns_no_displays() -> None:
    assert load_state((), (), None) == NoDisplays()


def test_display_draft_rejects_unadvertised_new_mode() -> None:
    live = mode(1920, 1080, 60)
    advertised = mode(2560, 1440, 120)
    monitor = display("DP-1", modes=(advertised,), live_mode=live)

    with pytest.raises(ValueError, match="mode"):
        DisplayDraft(
            monitor,
            DisplayChange(
                x=0,
                y=0,
                mode=mode(1280, 720, 60),
                enabled=True,
                scale=DisplayScale(1),
                rotation=Rotation.NORMAL,
            ),
        )


def test_editing_rejects_empty_drafts_and_invalid_selection() -> None:
    monitor = display("DP-1")
    state = load_state((monitor,), (), None)

    assert isinstance(state, Editing)
    with pytest.raises(ValueError, match="Draft list"):
        NonEmptyDrafts(())
    with pytest.raises(ValueError, match="Selected display"):
        select(state, 1)
    with pytest.raises(ValueError, match="Selected display"):
        replace(state, selection=Selected(1))


def test_editing_rejects_baseline_for_other_displays() -> None:
    state = load_state((display("DP-1"),), (), None)
    other = load_state((display("DP-2"),), (), None)

    assert isinstance(state, Editing)
    assert isinstance(other, Editing)
    with pytest.raises(ValueError, match="baseline"):
        replace(state, baseline=other.baseline)


def test_select_and_move_through_canvas_controller() -> None:
    monitor = display("DP-1")
    model = LayoutModel()
    model.state = load_state((monitor,), (), None)
    canvas = OutputsCanvasController(model)

    selected = canvas.select(0)
    moved = canvas.move_selected(300, 40)

    assert isinstance(selected, Editing)
    assert model.selected == 0
    assert isinstance(moved, Editing)
    assert moved.drafts.items[0].change.x == 300
    assert moved.drafts.items[0].change.y == 40
    assert moved.dirty
    unselected = canvas.select(None)
    assert isinstance(unselected, Editing)
    assert isinstance(unselected.selection, Unselected)
    assert model.selected is None


def test_selected_updates_require_a_selected_display() -> None:
    model = LayoutModel()
    model.state = load_state((display("DP-1"),), (), None)

    with pytest.raises(ValueError, match="No display"):
        move_selected(model.state, 10, 0)
    with pytest.raises(ValueError, match="No display"):
        OutputSettingsController(model).set_scale(DisplayScale(2))


def test_output_settings_controller_updates_selected_draft() -> None:
    live = mode(1920, 1080, 60)
    advertised = mode(2560, 1440, 120)
    model = selected_state(display("DP-1", modes=(advertised, live), live_mode=live))
    output = OutputSettingsController(model)

    output.set_mode(advertised)
    output.set_enabled(enabled=False)
    output.set_scale(DisplayScale(1.5))
    output.set_rotation(Rotation.CLOCKWISE_270)

    change = model.drafts[0].change
    assert change.mode == advertised
    assert not change.enabled
    assert change.scale == DisplayScale(1.5)
    assert change.rotation == Rotation.CLOCKWISE_270
    assert isinstance(model.state, Editing)
    assert model.state.dirty


def test_output_settings_reject_unavailable_mode_without_changing_state() -> None:
    monitor = display("DP-1")
    model = selected_state(monitor)
    previous = model.state

    with pytest.raises(ValueError, match="mode"):
        OutputSettingsController(model).set_mode(mode(2560, 1440, 120))

    assert model.state is previous


def test_refresh_decodes_state_into_named_editing_target() -> None:
    monitor = display("DP-1")
    sender = FakeSender(lambda _: state_reply((monitor,), layouts=("Desk",), active="Desk"))
    model = LayoutModel()

    state = LayoutSettingsController(model, sender).refresh()

    assert isinstance(state, Editing)
    assert model.state == state
    assert state.target == NamedTarget(CustomLayoutKey("Desk"))
    assert state.layouts == (CustomLayoutKey("Desk"),)
    assert state.drafts.items[0].display == monitor
    assert isinstance(sender.messages[0], StateRequest)


def test_refresh_without_displays_returns_no_displays() -> None:
    sender = FakeSender(lambda _: state_reply(()))
    model = LayoutModel()

    state = LayoutSettingsController(model, sender).refresh()

    assert state == NoDisplays()
    assert model.state == NoDisplays()


def test_refresh_failure_raises_system_error_with_message() -> None:
    sender = FakeSender(lambda _: Failure(code=FailureCode.OPERATION_FAILED, error="No Hyprland"))
    model = LayoutModel()

    with pytest.raises(RequestError, match="No Hyprland"):
        LayoutSettingsController(model, sender).refresh()
    assert model.state == LayoutModel().state


def test_apply_default_sends_placements() -> None:
    monitor = display("DP-1", x=120, y=-40, scale=1.5)
    model = selected_state(monitor)
    sender = FakeSender(lambda _: Acknowledgement())
    controller = LayoutSettingsController(model, sender)

    outcome = controller.apply()

    assert outcome == Accepted(None)
    request = sender.messages[0]
    assert isinstance(request, ApplyRequest)
    assert request.displays == [
        MonitorPlacementPayload.from_settings(monitor.key, model.drafts[0].change.to_settings())
    ]


def test_apply_named_layout_targets_active_layout() -> None:
    monitor = display("DP-1")
    model = LayoutModel()
    model.state = load_state((monitor,), (CustomLayoutKey("Desk"),), CustomLayoutKey("Desk"))
    OutputsCanvasController(model).select(0)
    sender = FakeSender(lambda _: Acknowledgement())

    outcome = LayoutSettingsController(model, sender).apply()

    assert outcome == Accepted(None)
    request = sender.messages[0]
    assert isinstance(request, ApplyNamedRequest)
    assert request.name == "Desk"


def test_apply_maps_connected_displays_changed_to_outcome() -> None:
    monitor = display("DP-1")
    model = selected_state(monitor)
    sender = FakeSender(
        lambda _: Failure(
            code=FailureCode.CONNECTED_DISPLAYS_CHANGED,
            error="Connected displays have changed; refresh and try again",
        )
    )

    outcome = LayoutSettingsController(model, sender).apply()

    assert isinstance(outcome, ConnectedDisplaysChanged)
    assert outcome.message == "Connected displays have changed; refresh and try again"


def test_apply_raises_system_error_for_unexpected_rejection() -> None:
    model = selected_state(display("DP-1"))
    sender = FakeSender(
        lambda _: Failure(code=FailureCode.LAYOUT_NOT_FOUND, error="Unknown layout")
    )

    with pytest.raises(RequestError, match="Unknown layout"):
        LayoutSettingsController(model, sender).apply()


def test_activate_default_and_named_send_current_display_keys() -> None:
    monitor = display("DP-1")
    model = selected_state(monitor)
    sender = FakeSender(lambda _: Acknowledgement())
    controller = LayoutSettingsController(model, sender)

    default_outcome = controller.activate(None)
    named_outcome = controller.activate(CustomLayoutKey("Desk"))

    assert default_outcome == Accepted(None)
    assert named_outcome == Accepted(None)
    default_request, named_request = sender.messages
    assert isinstance(default_request, ActivateRequest)
    assert isinstance(named_request, ActivateRequest)
    assert default_request.name is None
    assert named_request.name == "Desk"
    assert default_request.keys == [monitor.key]
    assert named_request.keys == [monitor.key]


def test_activate_maps_layout_not_found_to_outcome() -> None:
    model = selected_state(display("DP-1"))
    sender = FakeSender(
        lambda _: Failure(code=FailureCode.LAYOUT_NOT_FOUND, error="Unknown layout")
    )

    outcome = LayoutSettingsController(model, sender).activate(CustomLayoutKey("Desk"))

    assert outcome == NamedLayoutNotFound("Unknown layout")


def test_save_updates_model_layout_names() -> None:
    monitor = display("DP-1")
    model = selected_state(monitor)
    sender = FakeSender(lambda _: LayoutNamesReply(result=("Desk",)))
    controller = LayoutSettingsController(model, sender)

    outcome = controller.save(CustomLayoutKey("Desk"))

    assert outcome == Accepted((CustomLayoutKey("Desk"),))
    request = sender.messages[0]
    assert isinstance(request, SaveRequest)
    assert request.name == "Desk"
    assert request.displays == [
        MonitorPlacementPayload.from_settings(monitor.key, monitor.settings)
    ]
    assert isinstance(model.state, Editing)
    assert model.state.layouts == (CustomLayoutKey("Desk"),)


def test_save_maps_unsupported_mode_without_changing_layouts() -> None:
    model = selected_state(display("DP-1"))
    sender = FakeSender(
        lambda _: Failure(code=FailureCode.UNSUPPORTED_MODE, error="Invalid mode for DP-1")
    )

    outcome = LayoutSettingsController(model, sender).save(CustomLayoutKey("Desk"))

    assert outcome == UnsupportedDisplayMode("Invalid mode for DP-1")
    assert isinstance(model.state, Editing)
    assert model.state.layouts == ()


def test_delete_updates_layout_names() -> None:
    model = LayoutModel()
    model.state = load_state(
        (display("DP-1"),),
        (CustomLayoutKey("Desk"), CustomLayoutKey("Work")),
        None,
    )
    OutputsCanvasController(model).select(0)
    sender = FakeSender(lambda _: LayoutNamesReply(result=("Work",)))

    outcome = LayoutSettingsController(model, sender).delete(CustomLayoutKey("Desk"))

    assert outcome == Accepted((CustomLayoutKey("Work"),))
    request = sender.messages[0]
    assert isinstance(request, DeleteRequest)
    assert request.name == "Desk"
    assert isinstance(model.state, Editing)
    assert model.state.layouts == (CustomLayoutKey("Work"),)


def test_delete_maps_active_layout_deletion_to_outcome() -> None:
    model = LayoutModel()
    model.state = load_state(
        (display("DP-1"),),
        (CustomLayoutKey("Desk"),),
        CustomLayoutKey("Desk"),
    )
    OutputsCanvasController(model).select(0)
    sender = FakeSender(
        lambda _: Failure(
            code=FailureCode.ACTIVE_LAYOUT_DELETION,
            error="Switch away from the active layout before deleting it",
        )
    )

    outcome = LayoutSettingsController(model, sender).delete(CustomLayoutKey("Desk"))

    assert outcome == ActiveLayoutDeletion("Switch away from the active layout before deleting it")


def test_apply_without_loaded_displays_raises_system_error() -> None:
    model = LayoutModel()
    sender = FakeSender(lambda _: Acknowledgement())

    with pytest.raises(RequestError, match="not loaded"):
        LayoutSettingsController(model, sender).apply()
