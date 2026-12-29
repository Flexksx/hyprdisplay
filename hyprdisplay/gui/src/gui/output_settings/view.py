from collections.abc import Callable
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from gui.output_settings.controller import ROTATIONS, OutputSettingsController  # noqa: E402


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class OutputSettingsView(Gtk.Box):
    __gtype_name__ = "HyprdisplayOutputSettings"

    title: Gtk.Label = Gtk.Template.Child()
    mode: Gtk.DropDown = Gtk.Template.Child()
    enabled: Gtk.CheckButton = Gtk.Template.Child()
    scale: Gtk.SpinButton = Gtk.Template.Child()
    rotation: Gtk.DropDown = Gtk.Template.Child()

    def __init__(self, controller: OutputSettingsController, changed: Callable[[], None]) -> None:
        super().__init__()
        self.controller = controller
        self.changed = changed
        rotation_labels = [f"{rotation.value}°" for rotation in ROTATIONS]
        self.rotation.set_model(Gtk.StringList.new(rotation_labels))
        self.rotation.connect("notify::selected", self.rotation_changed)

    def show_output(self, index: int | None) -> None:
        self.set_sensitive(index is not None)
        if index is None:
            self.title.set_text("No display selected")
            return
        display = self.controller.model.drafts[index].display
        change = self.controller.model.drafts[index].change
        self.title.set_text(display["connector"])
        labels = [
            f"{mode['width']['value']} x {mode['height']['value']} @ "
            f"{mode['refresh_rate']['hertz']:g} Hz"
            for mode in display["available_modes"]
        ]
        selected = change.mode
        if selected is None and labels:
            selected = len(labels)
            labels.append("Select an advertised mode")
        with self.mode.freeze_notify():
            self.mode.set_model(Gtk.StringList.new(labels))
            self.mode.set_selected(Gtk.INVALID_LIST_POSITION if selected is None else selected)
        self.enabled.set_active(change.enabled)
        self.scale.set_value(change.scale.value)
        self.rotation.set_selected(ROTATIONS.index(change.rotation))

    @Gtk.Template.Callback()
    def mode_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        selected = self.mode.get_selected()
        if index is None or selected == Gtk.INVALID_LIST_POSITION:
            return
        advertised = self.controller.model.drafts[index].display["available_modes"]
        self.controller.select_mode(index, None if selected == len(advertised) else selected)
        self.changed()

    @Gtk.Template.Callback()
    def enabled_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        if index is not None:
            self.controller.set_enabled(index, enabled=self.enabled.get_active())
            self.changed()

    @Gtk.Template.Callback()
    def scale_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        if index is not None:
            self.controller.set_scale(index, self.scale.get_value())
            self.changed()

    def rotation_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        selected = self.rotation.get_selected()
        if index is not None and selected < len(ROTATIONS):
            self.controller.set_rotation(index, ROTATIONS[selected])
            self.changed()
