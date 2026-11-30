from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]


class LayoutSettingsView(Gtk.Box):
    def __init__(
        self,
        load: Callable[[str], None],
        save: Callable[[str], None],
        delete: Callable[[str], None],
        refresh: Callable[[], None],
        apply: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        row = Gtk.Box(spacing=8)
        for label, action in (("Refresh", refresh), ("Apply", apply)):
            button = Gtk.Button(label=label)
            button.connect("clicked", lambda _, callback=action: callback())
            row.append(button)
        self.append(row)
        row = Gtk.Box(spacing=8)
        self.layouts = Gtk.DropDown(model=Gtk.StringList.new(["No saved layouts"]), hexpand=True)
        self.layouts.set_sensitive(False)
        row.append(self.layouts)
        self.load_button = Gtk.Button(label="Load", sensitive=False)
        self.load_button.connect("clicked", lambda _: self.use_selected(load))
        row.append(self.load_button)
        self.delete_button = Gtk.Button(label="Delete", sensitive=False)
        self.delete_button.connect("clicked", lambda _: self.use_selected(delete))
        row.append(self.delete_button)
        self.append(row)
        row = Gtk.Box(spacing=8)
        self.name = Gtk.Entry(placeholder_text="Layout name", hexpand=True)
        row.append(self.name)
        button = Gtk.Button(label="Save layout")
        button.connect("clicked", lambda _: save(self.name.get_text()))
        row.append(button)
        self.append(row)

    def set_layouts(self, layouts: list[str]) -> None:
        self.layouts.set_model(Gtk.StringList.new(layouts or ["No saved layouts"]))
        self.layouts.set_sensitive(bool(layouts))
        self.load_button.set_sensitive(bool(layouts))
        self.delete_button.set_sensitive(bool(layouts))

    def use_selected(self, action: Callable[[str], None]) -> None:
        selected = self.layouts.get_selected_item()
        if selected is not None:
            action(selected.get_string())
