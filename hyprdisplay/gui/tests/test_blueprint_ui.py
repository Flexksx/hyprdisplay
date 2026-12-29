from collections.abc import Callable
from typing import cast

import gi
import pytest
from helpers import FakeSender, display, mode, state_reply
from pydantic import BaseModel

from core_model import DisplayScale
from gui.layout_editor import LayoutModel
from gui.layout_settings.controller import LayoutSettingsController
from gui.main import follow_system_color_scheme
from gui.output_settings.controller import OutputSettingsController
from gui.outputs_canvas.controller import OutputsCanvasController
from gui.outputs_canvas.geometry import layout_geometry
from gui.window import Window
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
    Request,
    SaveRequest,
    StateRequest,
)

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402  # ty: ignore[missing-module-member]


@pytest.fixture(scope="module")
def gtk_app() -> Gtk.Application:
    if Gdk.Display.get_default() is None:
        pytest.skip("GTK interaction requires a display")
    app = Gtk.Application()
    assert app.register()
    return app


type Confirmation = Callable[[str, str, str, Callable[[], None]], None]


def build_window(
    app: Gtk.Application,
    sender: FakeSender,
    *,
    confirm: Confirmation | None = None,
) -> tuple[Window, LayoutModel]:
    model = LayoutModel()
    if confirm is None:

        def accept(title: str, detail: str, action_label: str, then: Callable[[], None]) -> None:
            then()

        confirm = accept
    window = Window(
        app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, sender),
        confirm=confirm,
    )
    return window, model


def test_gui_follows_system_dark_and_light_preferences(gtk_app: Gtk.Application) -> None:
    settings = Gtk.Settings()
    scheme = "gtk-interface-color-scheme"
    dark_preference = "gtk-application-prefer-dark-theme"
    if settings.find_property(scheme) is None:
        pytest.skip("System color scheme requires GTK 4.20")
    settings.set_property(dark_preference, False)
    settings.set_property(scheme, Gtk.InterfaceColorScheme.DARK)

    follow_system_color_scheme(settings)

    assert settings.get_property(dark_preference) is True
    settings.set_property(scheme, Gtk.InterfaceColorScheme.LIGHT)
    assert settings.get_property(dark_preference) is False


def test_color_scheme_update_ignores_reentrant_scheme_notification() -> None:
    scheme = "gtk-interface-color-scheme"
    dark_preference = "gtk-application-prefer-dark-theme"

    class ReentrantSettings:
        def __init__(self) -> None:
            self.values: dict[str, object] = {
                scheme: Gtk.InterfaceColorScheme.DARK,
                dark_preference: False,
            }
            self.callbacks: list[Callable[..., None]] = []

        def find_property(self, name: str) -> object | None:
            return object() if name in self.values else None

        def get_property(self, name: str) -> object:
            return self.values[name]

        def set_property(self, name: str, value: object) -> None:
            self.values[name] = value
            if name == dark_preference:
                for callback in self.callbacks:
                    callback(self, None)

        def connect(self, signal: str, callback: Callable[..., None]) -> None:
            if signal == f"notify::{scheme}":
                self.callbacks.append(callback)

    settings = ReentrantSettings()

    follow_system_color_scheme(cast(Gtk.Settings, settings))

    assert settings.values[dark_preference] is True


def test_mode_dropdown_keeps_current_unadvertised_mode_selected(
    gtk_app: Gtk.Application,
) -> None:
    live = mode(1920, 1080, 60)
    advertised = mode(1920, 1080, 120)
    monitor = display("DP-1", modes=(advertised,), live_mode=live)
    sender = FakeSender(lambda message: state_reply((monitor,)))
    window, model = build_window(gtk_app, sender)
    try:
        window.present()

        assert window.output_view.modes == (live, advertised)
        assert window.output_view.mode.get_selected() == 0
        window.output_view.mode.set_selected(1)

        assert model.drafts[0].change.mode == advertised
    finally:
        window.destroy()


@pytest.mark.parametrize(
    ("active", "heading", "button_label", "expected_type", "target"),
    [
        (
            None,
            "Editing Default layout",
            "Save to Default layout",
            ApplyRequest,
            None,
        ),
        (
            "Gaming",
            "Editing layout: Gaming",
            "Save to Gaming",
            ApplyNamedRequest,
            "Gaming",
        ),
    ],
)
def test_apply_button_targets_the_layout_being_edited(
    gtk_app: Gtk.Application,
    active: str | None,
    heading: str,
    button_label: str,
    expected_type: type[BaseModel],
    target: str | None,
) -> None:
    monitor = display("DP-1")

    def handle(message: Request) -> BaseModel:
        if isinstance(message, StateRequest):
            return state_reply((monitor,), layouts=("Gaming",), active=active)
        return Acknowledgement()

    sender = FakeSender(handle)
    window, model = build_window(gtk_app, sender)
    try:
        window.present()
        assert window.editing_layout.get_text() == heading
        assert window.apply_label.get_text() == button_label
        window.apply_button.emit("clicked")

        apply_request = next(
            message
            for message in sender.messages
            if isinstance(message, (ApplyRequest, ApplyNamedRequest))
        )
        assert isinstance(apply_request, expected_type)
        assert apply_request.displays == [
            MonitorPlacementPayload.from_settings(monitor.key, monitor.settings)
        ]
        if target is not None:
            assert isinstance(apply_request, ApplyNamedRequest)
            assert apply_request.name == target
        assert window.message.get_text() == ""
        assert model.selected == 0
    finally:
        window.destroy()


def test_editing_display_settings_marks_draft_dirty_and_refresh_clears_it(
    gtk_app: Gtk.Application,
) -> None:
    monitor = display("DP-1")
    sender = FakeSender(lambda _: state_reply((monitor,)))
    confirmations: list[Callable[[], None]] = []

    def confirm(title: str, detail: str, action_label: str, then: Callable[[], None]) -> None:
        assert title and detail and action_label
        confirmations.append(then)

    window, model = build_window(gtk_app, sender, confirm=confirm)
    try:
        window.present()
        assert not window.dirty_label.get_visible()

        window.output_view.scale.set_value(1.5)

        assert window.dirty_label.get_visible()
        assert model.drafts[0].change.scale == DisplayScale(1.5)
        window.refresh()
        assert len(confirmations) == 1
        assert window.dirty_label.get_visible()
        assert model.drafts[0].change.scale == DisplayScale(1.5)
        confirmations.pop()()
        assert not window.dirty_label.get_visible()
        assert model.drafts[0].change.scale == DisplayScale(1)
    finally:
        window.destroy()


def test_display_selected_in_sidebar_can_be_dragged_out_of_overlap(
    gtk_app: Gtk.Application,
) -> None:
    monitors = (display("DP-1"), display("HDMI-A-1"), display("eDP-1"))
    sender = FakeSender(lambda _: state_reply(monitors))
    window, model = build_window(gtk_app, sender)
    try:
        window.present()
        row = window.display_list.get_row_at_index(1)
        assert row is not None
        window.display_list.select_row(row)
        assert window.output_view.title.get_text() == "HDMI-A-1"
        window.canvas.allocate(600, 400, -1, None)
        geometry = layout_geometry(model.drafts, 600, 400)
        x, y, width, height = geometry.rectangles[1]

        window.canvas.drag_begin(window.canvas, x + width / 2, y + height / 2)
        window.canvas.drag_update(window.canvas, 3 * width, 0)

        assert model.drafts[1].change.x > 1920
        assert model.drafts[0].change.x == model.drafts[2].change.x == 0
        assert window.display_list.get_selected_row() == row
    finally:
        window.destroy()


def test_canvas_arrow_keys_move_the_selected_display(gtk_app: Gtk.Application) -> None:
    monitor = display("DP-1")
    sender = FakeSender(lambda _: state_reply((monitor,)))
    window, model = build_window(gtk_app, sender)
    try:
        window.present()

        moved = window.canvas.key_pressed(window.canvas, Gdk.KEY_Right, 0, Gdk.ModifierType(0))

        assert moved
        assert model.drafts[0].change.x > 0
        assert model.drafts[0].change.y == 0
    finally:
        window.destroy()


def test_named_layout_switches_live_without_widening_sidebar(
    gtk_app: Gtk.Application,
) -> None:
    name = "Workstation" * 80
    monitor = display("DP-1")
    names = ["Desk"]
    active: str | None = None

    def handle(message: Request) -> BaseModel:
        nonlocal active
        if isinstance(message, StateRequest):
            return state_reply((monitor,), layouts=tuple(names), active=active)
        assert isinstance(message, ActivateRequest)
        assert message.keys == [monitor.key]
        active = message.name
        return Acknowledgement()

    sender = FakeSender(handle)
    window, _model = build_window(gtk_app, sender)
    try:
        window.present()
        width = window.sidebar.measure(Gtk.Orientation.HORIZONTAL, -1)
        names.append(name)
        window.refresh()
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        assert picker.get_visible() and picker.get_modal()
        assert picker.get_transient_for() == window
        assert window.sidebar.measure(Gtk.Orientation.HORIZONTAL, -1) == width
        row = picker.layouts.get_row_at_index(1)
        assert row is not None
        picker.layouts.select_row(row)

        picker.switch_button.emit("clicked")

        assert active == name
        assert window.active_layout.get_text() == name
        assert not picker.get_visible()
        assert window.default_button.get_visible()

        window.default_button.emit("clicked")

        assert active is None
        assert window.active_layout.get_text() == "Default"
        assert not window.default_button.get_visible()
        activations = [
            message.name for message in sender.messages if isinstance(message, ActivateRequest)
        ]
        assert activations == [name, None]
    finally:
        window.destroy()


@pytest.mark.parametrize(
    ("error", "saved_names", "launcher_label"),
    [("", ["Desk"], "Saved layouts"), ("Cannot save layout", [], "Save layout")],
)
def test_named_layout_create_from_empty_sidebar(
    gtk_app: Gtk.Application, error: str, saved_names: list[str], launcher_label: str
) -> None:
    monitor = display("DP-1")
    names: list[str] = []

    def handle(message: Request) -> BaseModel:
        if isinstance(message, StateRequest):
            return state_reply((monitor,), layouts=tuple(names))
        assert isinstance(message, SaveRequest)
        if error:
            return Failure(code=FailureCode.CONNECTED_DISPLAYS_CHANGED, error=error)
        names.append(message.name)
        return LayoutNamesReply(result=tuple(names))

    sender = FakeSender(handle)
    window, _model = build_window(gtk_app, sender)
    try:
        window.present()
        assert window.named_layouts_label.get_text() == "Save layout"
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        assert not picker.saved_layouts.get_visible()
        assert not picker.save_button.get_sensitive()
        picker.name.set_text("Desk")
        assert picker.save_button.get_sensitive()

        picker.save_button.emit("clicked")

        assert names == saved_names
        assert picker.get_visible() == bool(error)
        assert picker.name.get_text() == "Desk"
        assert picker.message.get_text() == error
        assert window.named_layouts_label.get_text() == launcher_label
    finally:
        window.destroy()


def test_deleting_last_named_layout_restores_save_action(gtk_app: Gtk.Application) -> None:
    monitor = display("DP-1")
    names = ["Desk"]

    def handle(message: Request) -> BaseModel:
        if isinstance(message, StateRequest):
            return state_reply((monitor,), layouts=tuple(names), active="Desk")
        assert isinstance(message, DeleteRequest)
        names.remove(message.name)
        return LayoutNamesReply(result=tuple(names))

    sender = FakeSender(handle)
    window, _model = build_window(gtk_app, sender)
    try:
        window.present()
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        row = picker.layouts.get_row_at_index(0)
        assert row is not None
        picker.layouts.select_row(row)

        picker.delete_button.emit("clicked")

        assert not names
        assert not picker.saved_layouts.get_visible()
        assert window.named_layouts_label.get_text() == "Save layout"
    finally:
        window.destroy()


def test_deleting_layout_asks_for_confirmation(gtk_app: Gtk.Application) -> None:
    monitor = display("DP-1")
    names = ["Desk"]

    def handle(message: Request) -> BaseModel:
        if isinstance(message, StateRequest):
            return state_reply((monitor,), layouts=tuple(names), active="Desk")
        assert isinstance(message, DeleteRequest)
        names.remove(message.name)
        return LayoutNamesReply(result=tuple(names))

    confirmations: list[Callable[[], None]] = []

    def confirm(title: str, detail: str, action_label: str, then: Callable[[], None]) -> None:
        assert title == "Delete layout?"
        assert "Desk" in detail
        assert action_label == "Delete"
        confirmations.append(then)

    sender = FakeSender(handle)
    window, _model = build_window(gtk_app, sender, confirm=confirm)
    try:
        window.present()
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        row = picker.layouts.get_row_at_index(0)
        assert row is not None
        picker.layouts.select_row(row)

        picker.delete_button.emit("clicked")

        assert names == ["Desk"]
        assert len(confirmations) == 1
        confirmations.pop()()
        assert names == []
    finally:
        window.destroy()


def test_no_displays_disables_layout_actions(gtk_app: Gtk.Application) -> None:
    sender = FakeSender(lambda _: state_reply(()))
    window, _model = build_window(gtk_app, sender)
    try:
        window.present()

        assert window.active_layout.get_text() == "No displays connected"
        assert window.editing_layout.get_text() == "No layout to edit"
        assert not window.apply_button.get_sensitive()
        assert not window.named_layouts_button.get_sensitive()
        assert window.message.get_text() == "Connect a display and refresh to start"
    finally:
        window.destroy()
