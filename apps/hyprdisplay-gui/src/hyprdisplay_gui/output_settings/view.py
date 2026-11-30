from collections.abc import Callable

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from hyprdisplay_gui.output_settings.controller import OutputSettingsController  # noqa: E402

ROTATIONS = (0, 90, 180, 270)


class OutputSettingsView(Gtk.Box):
    def __init__(self, controller: OutputSettingsController, changed: Callable[[], None]) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.controller = controller
        self.changed = changed
        self.title = Gtk.Label(label="No display selected", xalign=0)
        self.append(self.title)
        self.mode = Gtk.DropDown(model=Gtk.StringList.new(["No display selected"]))
        self.mode.connect("notify::selected", self.mode_changed)
        self.append(self.mode)
        self.enabled = Gtk.CheckButton(label="Monitor enabled")
        self.enabled.connect("toggled", self.enabled_changed)
        self.append(self.enabled)
        row = Gtk.Box(spacing=8)
        row.append(Gtk.Label(label="Scale"))
        self.scale = Gtk.SpinButton.new_with_range(0.1, 10, 0.05)
        self.scale.set_digits(2)
        self.scale.connect("value-changed", self.scale_changed)
        row.append(self.scale)
        row.append(Gtk.Label(label="Rotation"))
        self.rotation = Gtk.DropDown(model=Gtk.StringList.new(["0°", "90°", "180°", "270°"]))
        self.rotation.connect("notify::selected", self.rotation_changed)
        row.append(self.rotation)
        self.append(row)
        self.set_sensitive(False)

    def show_output(self, index: int | None) -> None:
        self.set_sensitive(index is not None)
        if index is None:
            self.title.set_text("No display selected")
            return
        display = self.controller.model.displays[index]
        change = self.controller.model.changes[index]
        self.title.set_text(display["connector"])
        labels = [
            f"{mode['width']['value']} x {mode['height']['value']} @ "
            f"{mode['refresh_rate']['hertz']:g} Hz"
            for mode in display["available_modes"]
        ]
        self.mode.set_model(Gtk.StringList.new(labels))
        self.mode.set_selected(change["mode"])
        self.enabled.set_active(change["enabled"])
        self.scale.set_value(change["scale"]["value"])
        self.rotation.set_selected(ROTATIONS.index(change["rotation"]))

    def mode_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        if index is not None and self.mode.get_selected() < len(
            self.controller.model.displays[index]["available_modes"]
        ):
            self.controller.select_mode(index, self.mode.get_selected())
            self.changed()

    def enabled_changed(self, *_: object) -> None:
        index = self.controller.model.selected
        if index is not None:
            self.controller.set_enabled(index, enabled=self.enabled.get_active())
            self.changed()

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
