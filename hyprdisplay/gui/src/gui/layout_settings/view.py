from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Pango  # noqa: E402  # ty: ignore[missing-module-member]

from core_model.layout import CustomLayoutKey  # noqa: E402


@dataclass(frozen=True, slots=True)
class NoSelection:
    pass


@dataclass(frozen=True, slots=True)
class SelectedLayout:
    key: CustomLayoutKey


type LayoutSelection = NoSelection | SelectedLayout


def parse_layout_name(text: str) -> CustomLayoutKey | None:
    try:
        return CustomLayoutKey(text)
    except ValueError:
        return None


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class LayoutSettingsView(Gtk.Window):
    __gtype_name__ = "HyprdisplayLayoutSettings"

    saved_layouts: Gtk.Box = Gtk.Template.Child()
    layouts: Gtk.ListBox = Gtk.Template.Child()
    switch_button: Gtk.Button = Gtk.Template.Child()
    delete_button: Gtk.Button = Gtk.Template.Child()
    save_button: Gtk.Button = Gtk.Template.Child()
    name: Gtk.Entry = Gtk.Template.Child()
    message: Gtk.Label = Gtk.Template.Child()

    def __init__(
        self,
        parent: Gtk.Window,
        activate: Callable[[CustomLayoutKey], None],
        save: Callable[[CustomLayoutKey], None],
        delete: Callable[[CustomLayoutKey], None],
    ) -> None:
        super().__init__(transient_for=parent)
        self.activate = activate
        self.save = save
        self.delete = delete
        self.keys: tuple[CustomLayoutKey, ...] = ()
        self.selection: LayoutSelection = NoSelection()
        self.parsed_name: CustomLayoutKey | None = None

    def open(self) -> None:
        self.name.set_text("")
        self.parsed_name = None
        self.message.set_text("")
        self.layouts.unselect_all()
        self.selection = NoSelection()
        self.switch_button.set_sensitive(False)
        self.delete_button.set_sensitive(False)
        self.present()
        if not self.saved_layouts.get_visible():
            self.name.grab_focus()

    @Gtk.Template.Callback()
    def row_selected(self, _: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        self.selection = self._selection_for(row)
        selected = isinstance(self.selection, SelectedLayout)
        self.switch_button.set_sensitive(selected)
        self.delete_button.set_sensitive(selected)

    def _selection_for(self, row: Gtk.ListBoxRow | None) -> LayoutSelection:
        if row is None:
            return NoSelection()
        index = row.get_index()
        if not 0 <= index < len(self.keys):
            return NoSelection()
        return SelectedLayout(self.keys[index])

    @Gtk.Template.Callback()
    def activate_selected(self, *_: object) -> None:
        match self.selection:
            case SelectedLayout(key=key):
                self.activate(key)
            case NoSelection():
                return

    @Gtk.Template.Callback()
    def delete_selected(self, _: Gtk.Button) -> None:
        match self.selection:
            case SelectedLayout(key=key):
                self.delete(key)
            case NoSelection():
                return

    @Gtk.Template.Callback()
    def name_changed(self, _: Gtk.Entry) -> None:
        self.parsed_name = parse_layout_name(self.name.get_text())
        self.save_button.set_sensitive(self.parsed_name is not None)

    @Gtk.Template.Callback()
    def save_named(self, _: Gtk.Widget) -> None:
        if self.parsed_name is not None:
            self.save(self.parsed_name)

    def set_layouts(
        self, keys: tuple[CustomLayoutKey, ...], active: CustomLayoutKey | None
    ) -> None:
        self.keys = keys
        self.layouts.remove_all()
        self.selection = NoSelection()
        self.switch_button.set_sensitive(False)
        self.delete_button.set_sensitive(False)
        for key in keys:
            label = f"{key.name} (active)" if key == active else key.name
            self.layouts.append(
                Gtk.Label(
                    label=label,
                    xalign=0,
                    ellipsize=Pango.EllipsizeMode.END,
                    tooltip_text=key.name,
                    margin_top=6,
                    margin_bottom=6,
                    margin_start=8,
                    margin_end=8,
                )
            )
        self.saved_layouts.set_visible(bool(keys))
