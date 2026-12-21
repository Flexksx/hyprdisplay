from collections.abc import Callable
from dataclasses import dataclass

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from hyprdisplay_gui.layout_settings.controller import LayoutSettingsController  # noqa: E402
from hyprdisplay_gui.layout_settings.view import LayoutSettingsView  # noqa: E402
from hyprdisplay_gui.output_settings.controller import OutputSettingsController  # noqa: E402
from hyprdisplay_gui.output_settings.view import OutputSettingsView  # noqa: E402
from hyprdisplay_gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from hyprdisplay_gui.outputs_canvas.view import LayoutCanvas  # noqa: E402


@dataclass(frozen=True)
class Success[T]:
    value: T


@dataclass(frozen=True)
class Failure:
    error: Exception


class Window(Gtk.ApplicationWindow):
    def __init__(
        self,
        app: Gtk.Application,
        canvas: OutputsCanvasController,
        output: OutputSettingsController,
        layout: LayoutSettingsController,
    ) -> None:
        super().__init__(application=app, title="Hyprdisplay")
        self.set_default_size(1050, 680)
        self.canvas_controller = canvas
        self.layout_controller = layout
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(18)
        box.set_margin_bottom(18)
        box.set_margin_start(18)
        box.set_margin_end(18)
        self.set_child(box)
        header = Gtk.Box(spacing=12)
        heading = Gtk.Label(label="Displays", xalign=0, hexpand=True)
        heading.add_css_class("title-2")
        header.append(heading)
        refresh_button = Gtk.Button(label="Refresh")
        refresh_button.set_tooltip_text("Discard changes and reload connected displays")
        refresh_button.connect("clicked", self.refresh)
        header.append(refresh_button)
        box.append(header)

        content = Gtk.Box(spacing=18, vexpand=True)
        box.append(content)
        arrangement = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, hexpand=True)
        content.append(arrangement)
        title = Gtk.Label(label="Arrangement", xalign=0)
        title.add_css_class("heading")
        arrangement.append(title)
        hint = Gtk.Label(
            label="Select a display to edit it. Drag to rearrange.", xalign=0, wrap=True
        )
        hint.add_css_class("dim-label")
        arrangement.append(hint)
        self.canvas = LayoutCanvas(canvas, self.select)
        frame = Gtk.Frame(child=self.canvas, vexpand=True)
        arrangement.append(frame)

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        sidebar.set_size_request(280, -1)
        sidebar.append(Gtk.Label(label="Selected display", xalign=0, css_classes=["heading"]))
        self.output_view = OutputSettingsView(output, self.canvas.queue_draw)
        sidebar.append(self.output_view)
        sidebar.append(Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL))
        self.layout_view = LayoutSettingsView(self.load, self.save, self.delete)
        sidebar.append(self.layout_view)
        sidebar_scroll = Gtk.ScrolledWindow(
            child=sidebar, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True
        )
        content.append(sidebar_scroll)

        footer = Gtk.Box(spacing=12)
        self.message = Gtk.Label(xalign=0, wrap=True)
        self.message.set_hexpand(True)
        footer.append(self.message)
        apply_button = Gtk.Button(label="Apply changes")
        apply_button.add_css_class("suggested-action")
        apply_button.connect("clicked", self.apply)
        footer.append(apply_button)
        box.append(footer)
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

    def refresh(self, *_: object) -> None:
        result = self.execute(self.layout_controller.refresh)
        if isinstance(result, Failure):
            return
        self.layout_view.set_layouts(result.value)
        self.select(0 if self.layout_controller.model.drafts else None)
        if not self.layout_controller.model.drafts:
            self.message.set_text("No monitors connected")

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
