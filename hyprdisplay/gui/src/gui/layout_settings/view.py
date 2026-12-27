from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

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


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class LayoutSettingsView(Gtk.Box):
    __gtype_name__ = "HyprdisplayLayoutSettings"

    layouts: Gtk.DropDown = Gtk.Template.Child()
    layout_actions: Gtk.Box = Gtk.Template.Child()
    name: Gtk.Entry = Gtk.Template.Child()

    def __init__(
        self,
        load: Callable[[str], None],
        save: Callable[[str], None],
        delete: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.layout_state: NoLayouts | SavedLayouts = NoLayouts()
        self.load = load
        self.save = save
        self.delete = delete

    @Gtk.Template.Callback()
    def load_selected(self, _: Gtk.Button) -> None:
        self.use_selected(self.load)

    @Gtk.Template.Callback()
    def delete_selected(self, _: Gtk.Button) -> None:
        self.use_selected(self.delete)

    @Gtk.Template.Callback()
    def save_named(self, _: Gtk.Button) -> None:
        self.save(self.name.get_text())

    def set_layouts(self, layouts: list[str]) -> None:
        self.layout_state = SavedLayouts(tuple(layouts)) if layouts else NoLayouts()
        self.layouts.set_model(Gtk.StringList.new(layouts))
        self.layouts.set_visible(bool(layouts))
        self.layout_actions.set_visible(bool(layouts))

    def use_selected(self, action: Callable[[str], None]) -> None:
        selected = self.layouts.get_selected()
        if isinstance(self.layout_state, SavedLayouts) and selected < len(self.layout_state.names):
            action(self.layout_state.names[selected])
