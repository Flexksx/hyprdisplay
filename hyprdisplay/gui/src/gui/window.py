from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from gui.layout_settings.controller import LayoutSettingsController  # noqa: E402
from gui.layout_settings.view import LayoutSettingsView  # noqa: E402
from gui.output_settings.controller import OutputSettingsController  # noqa: E402
from gui.output_settings.view import OutputSettingsView  # noqa: E402
from gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from gui.outputs_canvas.view import LayoutCanvas  # noqa: E402


@dataclass(frozen=True)
class Success[T]:
    value: T


@dataclass(frozen=True)
class Failure:
    error: Exception


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class Window(Gtk.ApplicationWindow):
    __gtype_name__ = "HyprdisplayWindow"

    canvas_frame: Gtk.Frame = Gtk.Template.Child()
    output_slot: Gtk.Box = Gtk.Template.Child()
    layout_slot: Gtk.Box = Gtk.Template.Child()
    message: Gtk.Label = Gtk.Template.Child()
    apply_button: Gtk.Button = Gtk.Template.Child()

    def __init__(
        self,
        app: Gtk.Application,
        canvas: OutputsCanvasController,
        output: OutputSettingsController,
        layout: LayoutSettingsController,
    ) -> None:
        super().__init__(application=app)
        self.canvas_controller = canvas
        self.layout_controller = layout
        self.canvas = LayoutCanvas(canvas, self.select)
        self.output_view = OutputSettingsView(output, self.canvas.queue_draw)
        self.layout_view = LayoutSettingsView(self.load, self.save, self.delete)
        self.canvas_frame.set_child(self.canvas)
        self.output_slot.append(self.output_view)
        self.layout_slot.append(self.layout_view)
        self.refresh()

    def execute[T](self, operation: Callable[..., T], *args: object) -> Success[T] | Failure:
        try:
            result = operation(*args)
        except (OSError, ValueError, KeyError) as error:
            self.message.set_text(str(error) or error.__class__.__name__)
            return Failure(error)
        self.message.set_text("")
        return Success(result)

    def select(self, index: int | None) -> None:
        self.canvas.drag_end()
        self.canvas_controller.select(None)
        self.output_view.show_output(index)
        self.canvas_controller.select(index)
        self.canvas.queue_draw()

    @Gtk.Template.Callback()
    def refresh(self, *_: object) -> None:
        result = self.execute(self.layout_controller.refresh)
        if isinstance(result, Failure):
            return
        self.layout_view.set_layouts(result.value)
        self.select(0 if self.layout_controller.model.drafts else None)
        if not self.layout_controller.model.drafts:
            self.message.set_text("No monitors connected")

    @Gtk.Template.Callback()
    def apply(self, *_: object) -> None:
        if isinstance(self.execute(self.layout_controller.apply), Success):
            self.refresh()

    def save(self, name: str) -> None:
        result = self.execute(self.layout_controller.save, name)
        if isinstance(result, Success):
            self.layout_view.set_layouts(result.value)

    def load(self, name: str) -> None:
        if isinstance(self.execute(self.layout_controller.load, name), Success):
            self.select(self.canvas_controller.model.selected)
            self.message.set_text("Layout loaded. Select Apply to use it.")

    def delete(self, name: str) -> None:
        result = self.execute(self.layout_controller.delete, name)
        if isinstance(result, Success):
            self.layout_view.set_layouts(result.value)
