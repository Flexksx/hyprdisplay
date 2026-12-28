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

    sidebar: Gtk.ScrolledWindow = Gtk.Template.Child()
    canvas_frame: Gtk.Frame = Gtk.Template.Child()
    display_list: Gtk.ListBox = Gtk.Template.Child()
    output_slot: Gtk.Box = Gtk.Template.Child()
    active_layout: Gtk.Label = Gtk.Template.Child()
    default_button: Gtk.Button = Gtk.Template.Child()
    named_layouts_button: Gtk.Button = Gtk.Template.Child()
    named_layouts_icon: Gtk.Image = Gtk.Template.Child()
    named_layouts_label: Gtk.Label = Gtk.Template.Child()
    message: Gtk.Label = Gtk.Template.Child()
    editing_layout: Gtk.Label = Gtk.Template.Child()
    apply_button: Gtk.Button = Gtk.Template.Child()
    apply_label: Gtk.Label = Gtk.Template.Child()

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
        self.layout_view = LayoutSettingsView(self, self.activate_profile, self.save, self.delete)
        self.canvas_frame.set_child(self.canvas)
        self.output_slot.append(self.output_view)
        self.refresh()

    def execute[T](
        self, operation: Callable[..., T], *args: object, status: Gtk.Label | None = None
    ) -> Success[T] | Failure:
        message = self.message if status is None else status
        try:
            result = operation(*args)
        except (OSError, ValueError, KeyError) as error:
            message.set_text(str(error) or error.__class__.__name__)
            return Failure(error)
        message.set_text("")
        return Success(result)

    def select(self, index: int | None) -> None:
        self.canvas.drag_end()
        self.canvas_controller.select(None)
        self.output_view.show_output(index)
        self.canvas_controller.select(index)
        row = self.display_list.get_row_at_index(index) if index is not None else None
        self.display_list.select_row(row)
        self.canvas.queue_draw()

    @Gtk.Template.Callback()
    def display_row_selected(self, _: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        index = row.get_index() if row is not None else None
        if index != self.canvas_controller.model.selected:
            self.select(index)

    @Gtk.Template.Callback()
    def refresh(self, *_: object) -> None:
        result = self.execute(self.layout_controller.refresh)
        if isinstance(result, Failure):
            return
        self.show_layouts(result.value.names)
        drafts = self.layout_controller.model.drafts
        active = result.value.active
        self.active_layout.set_text((active or "Default") if drafts else "No displays connected")
        self.active_layout.set_tooltip_text(active)
        self.default_button.set_visible(active is not None)
        self.named_layouts_button.set_sensitive(bool(drafts))
        self.apply_button.set_sensitive(bool(drafts))
        if active is None:
            self.editing_layout.set_text(
                "Editing Default layout" if drafts else "No layout to edit"
            )
            self.editing_layout.set_tooltip_text(None)
            self.apply_label.set_text("Apply to Default")
            self.apply_button.set_tooltip_text(
                "Apply and save changes to the layout restored on reconnect"
            )
        else:
            self.editing_layout.set_text(f"Editing named layout: {active}")
            self.editing_layout.set_tooltip_text(active)
            self.apply_label.set_text("Apply to named layout")
            self.apply_button.set_tooltip_text(f"Apply and save changes to {active} only")
        self.display_list.remove_all()
        for draft in drafts:
            self.display_list.append(Gtk.Label(label=draft.display["connector"], xalign=0))
        self.select(0 if drafts else None)
        if not drafts:
            self.message.set_text("No monitors connected")

    @Gtk.Template.Callback()
    def apply(self, *_: object) -> None:
        if isinstance(self.execute(self.layout_controller.apply), Success):
            self.refresh()

    @Gtk.Template.Callback()
    def open_named_layouts(self, _: Gtk.Button) -> None:
        self.layout_view.open()

    def show_layouts(self, names: list[str]) -> None:
        self.layout_view.set_layouts(names)
        self.named_layouts_label.set_text("Switch profile" if names else "Create")
        self.named_layouts_icon.set_from_icon_name(
            "view-list-symbolic" if names else "list-add-symbolic"
        )

    def save(self, name: str) -> None:
        result = self.execute(self.layout_controller.save, name, status=self.layout_view.message)
        if isinstance(result, Success):
            self.show_layouts(result.value)
            self.layout_view.close()

    @Gtk.Template.Callback()
    def activate_default(self, _: Gtk.Button) -> None:
        self.activate_profile(None)

    def activate_profile(self, name: str | None) -> None:
        status = self.layout_view.message if name is not None else self.message
        result = self.execute(self.layout_controller.activate, name, status=status)
        if isinstance(result, Success):
            self.layout_view.close()
            self.refresh()

    def delete(self, name: str) -> None:
        result = self.execute(self.layout_controller.delete, name, status=self.layout_view.message)
        if isinstance(result, Success):
            self.show_layouts(result.value)
