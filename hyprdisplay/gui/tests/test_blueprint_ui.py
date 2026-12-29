from collections.abc import Callable
from typing import cast

import gi
import pytest

from gui.layout_editor import LayoutModel
from gui.layout_settings.controller import LayoutSettingsController
from gui.main import follow_system_color_scheme
from gui.output_settings.controller import OutputSettingsController
from gui.outputs_canvas.controller import OutputsCanvasController
from gui.window import Window

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402  # ty: ignore[missing-module-member]

MODE = {"width": {"value": 1920}, "height": {"value": 1080}, "refresh_rate": {"hertz": 60}}


@pytest.fixture(scope="module")
def gtk_app() -> Gtk.Application:
    if Gdk.Display.get_default() is None:
        pytest.skip("GTK interaction requires a display")
    app = Gtk.Application()
    assert app.register()
    return app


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


def _monitor(connector: str) -> dict[str, object]:
    return {
        "connector": connector,
        "key": {"serial": connector},
        "available_modes": [MODE],
        "settings": {
            "mode": MODE,
            "position": {"x": 0, "y": 0},
            "scale": {"value": 1.0},
            "rotation": 0,
        },
        "enabled": True,
    }


def test_mode_dropdown_keeps_an_unadvertised_current_mode_unselected(
    gtk_app: Gtk.Application,
) -> None:
    advertised = MODE | {"refresh_rate": {"hertz": 120}}
    monitor = _monitor("DP-1") | {"available_modes": [advertised]}
    model = LayoutModel()

    def request(_action: str, **_values: object) -> object:
        return {"displays": [monitor], "layouts": [], "active_profile": None}

    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()

        assert window.output_view.mode.get_selected() == 1
        assert model.requested_displays()[0]["mode"] == MODE
        window.output_view.mode.set_selected(0)
        assert model.requested_displays()[0]["mode"] == advertised
    finally:
        window.destroy()


@pytest.mark.parametrize(
    ("active", "heading", "button_label", "action", "target"),
    [
        (None, "Editing Default layout", "Apply to Default", "apply", {}),
        (
            "Gaming",
            "Editing named layout: Gaming",
            "Apply to named layout",
            "apply_named",
            {"name": "Gaming"},
        ),
    ],
)
def test_apply_button_targets_the_layout_being_edited(
    gtk_app: Gtk.Application,
    active: str | None,
    heading: str,
    button_label: str,
    action: str,
    target: dict[str, str],
) -> None:
    monitor = _monitor("DP-1")
    applied: list[tuple[str, dict[str, object]]] = []

    def request(action: str, **values: object) -> object:
        if action == "state":
            return {"displays": [monitor], "layouts": ["Gaming"], "active_profile": active}
        applied.append((action, values))
        return None

    model = LayoutModel()
    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()
        assert window.editing_layout.get_text() == heading
        assert window.apply_label.get_text() == button_label
        window.output_view.scale.set_value(1.5)
        window.apply_button.emit("clicked")

        assert applied == [
            (
                action,
                {
                    **target,
                    "displays": [
                        {
                            "key": monitor["key"],
                            "x": 0,
                            "y": 0,
                            "mode": MODE,
                            "scale": {"value": 1.5},
                            "rotation": 0,
                            "enabled": True,
                        }
                    ],
                },
            )
        ]
    finally:
        window.destroy()


def test_display_selected_in_sidebar_can_be_dragged_out_of_overlap(
    gtk_app: Gtk.Application,
) -> None:
    monitors = [_monitor("DP-1"), _monitor("HDMI-A-1"), _monitor("eDP-1")]

    def request(action: str, **_values: object) -> object:
        assert action == "state"
        return {"displays": monitors, "layouts": [], "active_profile": None}

    model = LayoutModel()
    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()
        row = window.display_list.get_row_at_index(1)
        assert row is not None
        window.display_list.select_row(row)
        assert window.output_view.title.get_text() == "HDMI-A-1"
        window.canvas.allocate(600, 400, -1, None)
        rectangles, _ = window.canvas.rectangles(600, 400)
        x, y, width, height = rectangles[1]

        window.canvas.drag_begin(window.canvas, x + width / 2, y + height / 2)
        window.canvas.drag_update(window.canvas, 3 * width, 0)

        assert model.drafts[1].change.x > 1920
        assert model.drafts[0].change.x == model.drafts[2].change.x == 0
        assert window.display_list.get_selected_row() == row
    finally:
        window.destroy()


def test_profile_picker_switches_live_without_widening_sidebar(
    gtk_app: Gtk.Application,
) -> None:
    name = "Workstation" * 80
    monitor = _monitor("DP-1")
    names = ["Desk"]
    switches: list[object] = []
    active: object = None

    def request(action: str, **values: object) -> object:
        nonlocal active
        if action == "state":
            return {"displays": [monitor], "layouts": names, "active_profile": active}
        assert action == "activate"
        assert values["keys"] == [monitor["key"]]
        active = values["name"]
        switches.append(active)
        return None

    model = LayoutModel()
    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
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

        assert switches == [name]
        assert window.active_layout.get_text() == name
        assert not picker.get_visible()
        assert window.default_button.get_visible()

        window.default_button.emit("clicked")

        assert switches == [name, None]
        assert window.active_layout.get_text() == "Default"
        assert not window.default_button.get_visible()
    finally:
        window.destroy()


@pytest.mark.parametrize(
    ("error", "saved_names", "launcher_label"),
    [("", ["Desk"], "Switch profile"), ("Cannot save layout", [], "Create")],
)
def test_named_layout_create_from_empty_sidebar(
    gtk_app: Gtk.Application, error: str, saved_names: list[str], launcher_label: str
) -> None:
    monitor = _monitor("DP-1")
    names: list[str] = []

    def request(action: str, **values: object) -> object:
        if action == "state":
            return {"displays": [monitor], "layouts": names, "active_profile": None}
        assert action == "save"
        if error:
            raise ValueError(error)
        names.append(str(values["name"]))
        return None

    model = LayoutModel()
    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()
        assert window.named_layouts_label.get_text() == "Create"
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        assert not picker.saved_layouts.get_visible()
        assert not picker.save_button.get_sensitive()
        picker.name.set_text("Desk")

        picker.save_button.emit("clicked")

        assert names == saved_names
        assert picker.get_visible() == bool(error)
        assert picker.name.get_text() == "Desk"
        assert picker.message.get_text() == error
        assert window.named_layouts_label.get_text() == launcher_label
    finally:
        window.destroy()


def test_deleting_last_named_layout_restores_create_action(gtk_app: Gtk.Application) -> None:
    monitor = _monitor("DP-1")
    names = ["Desk"]

    def request(action: str, **values: object) -> object:
        if action == "state":
            return {"displays": [monitor], "layouts": names, "active_profile": None}
        assert action == "delete"
        names.remove(str(values["name"]))
        return names

    model = LayoutModel()
    window = Window(
        gtk_app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()
        window.named_layouts_button.emit("clicked")
        picker = window.layout_view
        picker.layouts.select_row(picker.layouts.get_row_at_index(0))

        picker.delete_button.emit("clicked")

        assert not names
        assert not picker.saved_layouts.get_visible()
        assert window.named_layouts_label.get_text() == "Create"
    finally:
        window.destroy()
