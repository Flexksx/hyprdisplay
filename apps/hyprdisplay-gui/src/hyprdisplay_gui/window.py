from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from hyprdisplay_gui.layout_settings.controller import LayoutSettingsController  # noqa: E402
from hyprdisplay_gui.layout_settings.view import LayoutSettingsView  # noqa: E402
from hyprdisplay_gui.output_settings.controller import OutputSettingsController  # noqa: E402
from hyprdisplay_gui.output_settings.view import OutputSettingsView  # noqa: E402
from hyprdisplay_gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from hyprdisplay_gui.outputs_canvas.view import LayoutCanvas  # noqa: E402


class Window(Gtk.ApplicationWindow):
    def __init__(
        self,
        app: Gtk.Application,
        canvas: OutputsCanvasController,
        output: OutputSettingsController,
        layout: LayoutSettingsController,
    ) -> None:
        super().__init__(application=app, title="Hyprdisplay")
        self.set_default_size(800, 600)
        self.canvas_controller = canvas
        self.layout_controller = layout
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        self.set_child(box)
        self.canvas = LayoutCanvas(canvas, self.select)
        box.append(self.canvas)
        self.output_view = OutputSettingsView(output, self.canvas.queue_draw)
        box.append(self.output_view)
        self.layout_view = LayoutSettingsView(
            self.load, self.save, self.delete, self.refresh, self.apply
        )
        box.append(self.layout_view)
        self.message = Gtk.Label(xalign=0, wrap=True)
        box.append(self.message)
        self.refresh()

    def execute(self, operation: Callable[..., Any], *args: object) -> Any:  # noqa: ANN401
        try:
            result = operation(*args)
            self.message.set_text("")
            return result
        except (OSError, ValueError, KeyError) as error:
            self.message.set_text(str(error))
            return None

    def select(self, index: int | None) -> None:
        self.canvas_controller.select(None)
        self.output_view.show_output(index)
        self.canvas_controller.select(index)
        self.canvas.queue_draw()

    def refresh(self, *_: object) -> None:
        layouts = self.execute(self.layout_controller.refresh)
        if layouts is None:
            return
        self.layout_view.set_layouts(layouts)
        self.select(0 if self.layout_controller.model.displays else None)
        if not self.layout_controller.model.displays:
            self.message.set_text("No monitors connected")

    def apply(self, *_: object) -> None:
        self.execute(self.layout_controller.apply)
        if not self.message.get_text():
            self.refresh()

    def save(self, name: str) -> None:
        layouts = self.execute(self.layout_controller.save, name)
        if layouts is not None:
            self.layout_view.set_layouts(layouts)

    def load(self, name: str) -> None:
        self.execute(self.layout_controller.load, name)
        if not self.message.get_text():
            self.select(self.canvas_controller.model.selected)
            self.message.set_text("Layout loaded. Select Apply to use it.")

    def delete(self, name: str) -> None:
        layouts = self.execute(self.layout_controller.delete, name)
        if layouts is not None:
            self.layout_view.set_layouts(layouts)
