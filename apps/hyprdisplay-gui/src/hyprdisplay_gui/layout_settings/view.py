from collections.abc import Callable
from dataclasses import dataclass

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]


@dataclass(frozen=True)
class NoLayouts:
    pass


@dataclass(frozen=True)
class SavedLayouts:
    names: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.names:
            raise ValueError("Saved layouts must not be empty")


class LayoutSettingsView(Gtk.Box):
    def __init__(
        self,
        load: Callable[[str], None],
        save: Callable[[str], None],
        delete: Callable[[str], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        title = Gtk.Label(label="Named layouts", xalign=0)
        title.add_css_class("heading")
        self.append(title)
        self.layout_state: NoLayouts | SavedLayouts = NoLayouts()
        self.layouts = Gtk.DropDown(model=Gtk.StringList.new(["No saved layouts"]), hexpand=True)
        self.append(self.layouts)
        row = Gtk.Box(spacing=8)
        self.load_button = Gtk.Button(label="Load")
        self.load_button.set_hexpand(True)
        self.load_button.connect("clicked", lambda _: self.use_selected(load))
        row.append(self.load_button)
        self.delete_button = Gtk.Button(label="Delete")
        self.delete_button.set_hexpand(True)
        self.delete_button.connect("clicked", lambda _: self.use_selected(delete))
        row.append(self.delete_button)
        self.append(row)
        self.layout_actions = row
        add_layout = Gtk.Expander(label="Add named layout")
        form = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.name = Gtk.Entry(placeholder_text="Layout name", hexpand=True)
        form.append(self.name)
        button = Gtk.Button(label="Save named layout")
        button.connect("clicked", lambda _: save(self.name.get_text()))
        form.append(button)
        add_layout.set_child(form)
        self.append(add_layout)
        self.set_layouts([])

    def set_layouts(self, layouts: list[str]) -> None:
        self.layout_state = SavedLayouts(tuple(layouts)) if layouts else NoLayouts()
        self.layouts.set_model(Gtk.StringList.new(layouts or ["No saved layouts"]))
        self.layouts.set_visible(bool(layouts))
        self.layout_actions.set_visible(bool(layouts))

    def use_selected(self, action: Callable[[str], None]) -> None:
        selected = self.layouts.get_selected()
        if isinstance(self.layout_state, SavedLayouts) and selected < len(self.layout_state.names):
            action(self.layout_state.names[selected])
