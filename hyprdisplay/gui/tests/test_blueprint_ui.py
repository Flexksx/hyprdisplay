import gi
import pytest

from gui.layout_editor import LayoutModel
from gui.layout_settings.controller import LayoutSettingsController
from gui.output_settings.controller import OutputSettingsController
from gui.outputs_canvas.controller import OutputsCanvasController
from gui.window import Window

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, Gtk  # noqa: E402  # ty: ignore[missing-module-member]


def test_apply_button_sends_scale_from_output_spin_button() -> None:
    if Gdk.Display.get_default() is None:
        pytest.skip("GTK interaction requires a display")
    mode = {"width": {"value": 1920}, "height": {"value": 1080}, "refresh_rate": {"hertz": 60}}
    monitor = {
        "connector": "DP-1",
        "key": {"serial": "test-monitor"},
        "available_modes": [mode],
        "settings": {
            "mode": mode,
            "position": {"x": 0, "y": 0},
            "scale": {"value": 1.0},
            "rotation": 0,
        },
        "enabled": True,
    }
    applied: list[object] = []

    def request(action: str, **values: object) -> object:
        if action == "state":
            return {"displays": [monitor], "layouts": []}
        assert action == "apply"
        applied.append(values["displays"])
        return None

    app = Gtk.Application()
    assert app.register()
    model = LayoutModel()
    window = Window(
        app,
        OutputsCanvasController(model),
        OutputSettingsController(model),
        LayoutSettingsController(model, request),
    )
    try:
        window.present()
        window.output_view.scale.set_value(1.5)
        window.apply_button.emit("clicked")

        assert applied == [
            [
                {
                    "key": monitor["key"],
                    "x": 0,
                    "y": 0,
                    "mode": mode,
                    "scale": {"value": 1.5},
                    "rotation": 0,
                    "enabled": True,
                }
            ]
        ]
    finally:
        window.destroy()
