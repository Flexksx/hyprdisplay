from collections.abc import Callable
from pathlib import Path
from typing import cast

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Pango", "1.0")
from gi.repository import Gtk, Pango  # noqa: E402  # ty: ignore[missing-module-member]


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
        activate: Callable[[str], None],
        save: Callable[[str], None],
        delete: Callable[[str], None],
    ) -> None:
        super().__init__(transient_for=parent)
        self.activate = activate
        self.save = save
        self.delete = delete

    def open(self) -> None:
        self.name.set_text("")
        self.message.set_text("")
        self.present()
        if not self.saved_layouts.get_visible():
            self.name.grab_focus()

    @Gtk.Template.Callback()
    def row_selected(self, _: Gtk.ListBox, row: Gtk.ListBoxRow | None) -> None:
        self.switch_button.set_sensitive(row is not None)
        self.delete_button.set_sensitive(row is not None)

    @Gtk.Template.Callback()
    def activate_selected(self, *_: object) -> None:
        name = self.selected_name()
        if name is not None:
            self.activate(name)

    @Gtk.Template.Callback()
    def delete_selected(self, _: Gtk.Button) -> None:
        name = self.selected_name()
        if name is not None:
            self.delete(name)

    @Gtk.Template.Callback()
    def name_changed(self, _: Gtk.Entry) -> None:
        self.save_button.set_sensitive(bool(self.name.get_text().strip()))

    @Gtk.Template.Callback()
    def save_named(self, _: Gtk.Widget) -> None:
        name = self.name.get_text()
        if name.strip():
            self.save(name)

    def set_layouts(self, names: list[str]) -> None:
        self.layouts.remove_all()
        for name in names:
            self.layouts.append(
                Gtk.Label(
                    label=name,
                    xalign=0,
                    ellipsize=Pango.EllipsizeMode.END,
                    tooltip_text=name,
                    margin_top=6,
                    margin_bottom=6,
                    margin_start=8,
                    margin_end=8,
                )
            )
        self.saved_layouts.set_visible(bool(names))

    def selected_name(self) -> str | None:
        row = self.layouts.get_selected_row()
        label = row.get_child() if row is not None else None
        if not isinstance(label, Gtk.Label):
            return None
        return cast(str, label.get_text())
