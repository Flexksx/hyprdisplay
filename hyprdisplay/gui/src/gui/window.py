from collections.abc import Callable
from pathlib import Path
from typing import assert_never

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from core_model.layout import CustomLayoutKey  # noqa: E402
from gui.layout_editor import (  # noqa: E402
    DefaultTarget,
    Editing,
    EditorState,
    LayoutTarget,
    NamedTarget,
    NoDisplays,
    NotLoaded,
)
from gui.layout_settings.controller import (  # noqa: E402
    Accepted,
    ActivateOutcome,
    ActiveLayoutChanged,
    ActiveLayoutDeletion,
    ApplyOutcome,
    ConnectedDisplaysChanged,
    DeleteOutcome,
    LayoutSettingsController,
    NamedLayoutNotFound,
    NoConnectedDisplays,
    RequestError,
    SaveOutcome,
    UnsupportedDisplayMode,
)
from gui.layout_settings.view import LayoutSettingsView  # noqa: E402
from gui.output_settings.controller import OutputSettingsController  # noqa: E402
from gui.output_settings.view import OutputSettingsView  # noqa: E402
from gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from gui.outputs_canvas.view import LayoutCanvas  # noqa: E402

type Confirmation = Callable[[str, str, str, Callable[[], None]], None]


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
    dirty_label: Gtk.Label = Gtk.Template.Child()
    apply_button: Gtk.Button = Gtk.Template.Child()
    apply_label: Gtk.Label = Gtk.Template.Child()

    def __init__(
        self,
        app: Gtk.Application,
        canvas: OutputsCanvasController,
        output: OutputSettingsController,
        layout: LayoutSettingsController,
        *,
        confirm: Confirmation | None = None,
    ) -> None:
        super().__init__(application=app)
        self.canvas_controller = canvas
        self.layout_controller = layout
        self.confirm = self._confirm_action if confirm is None else confirm
        self.canvas = LayoutCanvas(canvas, self.select, self.draft_changed)
        self.output_view = OutputSettingsView(output, self.output_changed, self.report_error)
        self.layout_view = LayoutSettingsView(
            self, self.activate_layout, self.save, self.confirm_delete
        )
        self.canvas_frame.set_child(self.canvas)
        self.output_slot.append(self.output_view)
        self.reload()

    def execute[T](
        self, operation: Callable[[], T], *, status: Gtk.Label | None = None
    ) -> T | None:
        target = self.message if status is None else status
        try:
            return operation()
        except (OSError, ValueError, RequestError) as error:
            target.set_text(str(error) or error.__class__.__name__)
            return None

    def is_dirty(self) -> bool:
        state = self.canvas_controller.model.state
        return isinstance(state, Editing) and state.dirty

    def request_discard(self, detail: str, then: Callable[[], None]) -> None:
        if self.is_dirty():
            self.confirm("Discard unsaved changes?", detail, "Discard", then)
        else:
            then()

    def confirm_delete(self, key: CustomLayoutKey) -> None:
        self.confirm(
            "Delete layout?",
            f"Delete the saved layout {key.name}?",
            "Delete",
            lambda: self.delete(key),
        )

    def _confirm_action(
        self, title: str, detail: str, action_label: str, on_confirm: Callable[[], None]
    ) -> None:
        dialog = Gtk.AlertDialog(
            message=title,
            detail=detail,
            buttons=["Cancel", action_label],
        )
        dialog.set_cancel_button(0)
        dialog.set_default_button(0)

        def chosen(alert: Gtk.AlertDialog, result: Gio.AsyncResult) -> None:
            try:
                choice = alert.choose_finish(result)
            except GLib.Error:
                return
            if choice == 1:
                on_confirm()

        dialog.choose(self, None, chosen)

    def report_error(self, message: str) -> None:
        self.message.set_text(message)

    def draft_changed(self, state: EditorState) -> None:
        self.dirty_label.set_visible(isinstance(state, Editing) and state.dirty)
        self.canvas.describe_selection(state)
        self.canvas.queue_draw()

    def output_changed(self) -> None:
        self.draft_changed(self.canvas_controller.model.state)

    def select(self, index: int | None) -> None:
        self.canvas.drag_end()
        state = self.canvas_controller.select(index)
        self.output_view.show_output(state)
        row = self.display_list.get_row_at_index(index) if index is not None else None
        self.display_list.select_row(row)
        self.canvas.describe_selection(state)
        self.canvas.queue_draw()

    @Gtk.Template.Callback()
    def display_row_selected(self, _: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        index = row.get_index() if row is not None else None
        if index != self.canvas_controller.model.selected:
            self.select(index)

    @Gtk.Template.Callback()
    def refresh(self, *_: object) -> None:
        self.request_discard(
            "Refresh reloads the connected displays and discards your unsaved changes.",
            self.reload,
        )

    def reload(self) -> None:
        state = self.execute(self.layout_controller.refresh)
        if state is None:
            return
        self.message.set_text("")
        self.show_state(state)
        self.select(0 if isinstance(state, Editing) else None)

    def show_state(self, state: EditorState) -> None:
        self.show_layouts(state)
        self.display_list.remove_all()
        match state:
            case Editing() as editing:
                for draft in editing.drafts.items:
                    self.display_list.append(Gtk.Label(label=draft.display.connector, xalign=0))
                self.show_target(editing.target)
                self.named_layouts_button.set_sensitive(True)
                self.apply_button.set_sensitive(True)
                self.dirty_label.set_visible(editing.dirty)
            case NoDisplays():
                self.show_no_target()
                self.message.set_text("Connect a display and refresh to start")
            case NotLoaded():
                self.show_no_target()

    def show_target(self, target: LayoutTarget) -> None:
        match target:
            case DefaultTarget():
                self.active_layout.set_text("Default")
                self.active_layout.set_tooltip_text(None)
                self.default_button.set_visible(False)
                self.editing_layout.set_text("Editing Default layout")
                self.editing_layout.set_tooltip_text(None)
                self.apply_label.set_text("Save to Default layout")
                self.apply_button.set_tooltip_text("Save changes to Default layout and apply them")
            case NamedTarget(key=key):
                self.active_layout.set_text(key.name)
                self.active_layout.set_tooltip_text(key.name)
                self.default_button.set_visible(True)
                self.editing_layout.set_text(f"Editing layout: {key.name}")
                self.editing_layout.set_tooltip_text(key.name)
                self.apply_label.set_text(f"Save to {key.name}")
                self.apply_button.set_tooltip_text(f"Save changes to {key.name} and apply them")

    def show_no_target(self) -> None:
        self.active_layout.set_text("No displays connected")
        self.active_layout.set_tooltip_text(None)
        self.default_button.set_visible(False)
        self.named_layouts_button.set_sensitive(False)
        self.apply_button.set_sensitive(False)
        self.editing_layout.set_text("No layout to edit")
        self.editing_layout.set_tooltip_text(None)
        self.apply_label.set_text("Save to Default layout")
        self.apply_button.set_tooltip_text(None)
        self.dirty_label.set_visible(False)

    def show_layouts(self, state: EditorState) -> None:
        match state:
            case Editing() as editing:
                active = editing.target.key if isinstance(editing.target, NamedTarget) else None
                self.layout_view.set_layouts(editing.layouts, active)
                self.show_layout_button(editing.layouts)
            case NoDisplays() | NotLoaded():
                self.layout_view.set_layouts((), None)
                self.show_layout_button(())

    def show_layout_button(self, layouts: tuple[CustomLayoutKey, ...]) -> None:
        if layouts:
            self.named_layouts_label.set_text("Saved layouts")
            self.named_layouts_icon.set_from_icon_name("view-list-symbolic")
        else:
            self.named_layouts_label.set_text("Save layout")
            self.named_layouts_icon.set_from_icon_name("list-add-symbolic")

    @Gtk.Template.Callback()
    def apply(self, *_: object) -> None:
        outcome: ApplyOutcome | None = self.execute(self.layout_controller.apply)
        if outcome is None:
            return
        match outcome:
            case Accepted():
                self.message.set_text("")
                self.reload()
            case (
                ConnectedDisplaysChanged(message=message)
                | ActiveLayoutChanged(message=message)
                | UnsupportedDisplayMode(message=message)
            ):
                self.message.set_text(message)
            case _ as unreachable:
                assert_never(unreachable)

    @Gtk.Template.Callback()
    def open_named_layouts(self, _: Gtk.Button) -> None:
        self.layout_view.open()

    def save(self, key: CustomLayoutKey) -> None:
        outcome: SaveOutcome | None = self.execute(
            lambda: self.layout_controller.save(key), status=self.layout_view.message
        )
        if outcome is None:
            return
        match outcome:
            case Accepted():
                self.layout_view.message.set_text("")
                self.show_layouts(self.canvas_controller.model.state)
                self.layout_view.close()
            case (
                ConnectedDisplaysChanged(message=message)
                | NoConnectedDisplays(message=message)
                | UnsupportedDisplayMode(message=message)
            ):
                self.layout_view.message.set_text(message)
            case _ as unreachable:
                assert_never(unreachable)

    @Gtk.Template.Callback()
    def activate_default(self, _: Gtk.Button) -> None:
        self.activate_layout(None)

    def activate_layout(self, key: CustomLayoutKey | None) -> None:
        self.request_discard(
            "Using another layout discards your unsaved changes.",
            lambda: self.send_activate(key),
        )

    def send_activate(self, key: CustomLayoutKey | None) -> None:
        status = self.layout_view.message if key is not None else self.message
        outcome: ActivateOutcome | None = self.execute(
            lambda: self.layout_controller.activate(key), status=status
        )
        if outcome is None:
            return
        match outcome:
            case Accepted():
                status.set_text("")
                self.layout_view.close()
                self.reload()
            case NamedLayoutNotFound(message=message):
                status.set_text(message)
                if not self.is_dirty():
                    self.reload()
            case (
                ConnectedDisplaysChanged(message=message)
                | NoConnectedDisplays(message=message)
                | UnsupportedDisplayMode(message=message)
            ):
                status.set_text(message)
            case _ as unreachable:
                assert_never(unreachable)

    def delete(self, key: CustomLayoutKey) -> None:
        outcome: DeleteOutcome | None = self.execute(
            lambda: self.layout_controller.delete(key), status=self.layout_view.message
        )
        if outcome is None:
            return
        match outcome:
            case Accepted():
                self.layout_view.message.set_text("")
                self.show_layouts(self.canvas_controller.model.state)
            case NamedLayoutNotFound(message=message):
                self.layout_view.message.set_text(message)
                if not self.is_dirty():
                    self.reload()
            case ConnectedDisplaysChanged(message=message) | ActiveLayoutDeletion(message=message):
                self.layout_view.message.set_text(message)
            case _ as unreachable:
                assert_never(unreachable)
