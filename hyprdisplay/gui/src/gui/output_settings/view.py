from collections.abc import Callable
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from core_model import DisplayScale  # noqa: E402
from core_model.display import Display, DisplayMode, NoDisplayModes  # noqa: E402
from gui.layout_editor import EditorState, selected_draft  # noqa: E402
from gui.output_settings.controller import (  # noqa: E402
    ROTATION_LABELS,
    ROTATIONS,
    OutputSettingsController,
)


def format_mode(mode: DisplayMode) -> str:
    resolution = mode.resolution
    return f"{resolution.width.value} x {resolution.height.value} @ {mode.refresh_rate.hertz:g} Hz"


def available_modes(display: Display) -> tuple[DisplayMode, ...]:
    modes = display.available_modes
    return () if isinstance(modes, NoDisplayModes) else modes.modes


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class OutputSettingsView(Gtk.Box):
    __gtype_name__ = "HyprdisplayOutputSettings"

    title: Gtk.Label = Gtk.Template.Child()
    mode: Gtk.DropDown = Gtk.Template.Child()
    enabled: Gtk.CheckButton = Gtk.Template.Child()
    scale: Gtk.SpinButton = Gtk.Template.Child()
    rotation: Gtk.DropDown = Gtk.Template.Child()

    def __init__(
        self,
        controller: OutputSettingsController,
        changed: Callable[[], None],
        report_error: Callable[[str], None],
    ) -> None:
        super().__init__()
        self.controller = controller
        self.changed = changed
        self.report_error = report_error
        self.modes: tuple[DisplayMode, ...] = ()
        self.updating = False
        self.rotation.set_model(Gtk.StringList.new(list(ROTATION_LABELS)))
        self.rotation.connect("notify::selected", self.rotation_changed)

    def show_output(self, state: EditorState) -> None:
        draft = selected_draft(state)
        self.updating = True
        try:
            if draft is None:
                self.set_sensitive(False)
                self.title.set_text("No display selected")
                return
            self.set_sensitive(True)
            self.title.set_text(draft.display.connector)
            advertised = available_modes(draft.display)
            current = draft.change.mode
            if current in advertised:
                self.modes = advertised
                labels = [format_mode(mode) for mode in advertised]
            else:
                self.modes = (current, *advertised)
                labels = [
                    f"{format_mode(current)} (current, not advertised)",
                    *(format_mode(mode) for mode in advertised),
                ]
            self.mode.set_model(Gtk.StringList.new(labels))
            self.mode.set_selected(self.modes.index(current))
            self.enabled.set_active(draft.change.enabled)
            self.scale.set_value(draft.change.scale.value)
            self.rotation.set_selected(ROTATIONS.index(draft.change.rotation))
        finally:
            self.updating = False

    @Gtk.Template.Callback()
    def mode_changed(self, *_: object) -> None:
        if self.updating:
            return
        selected = self.mode.get_selected()
        if not 0 <= selected < len(self.modes):
            return
        self.controller.set_mode(self.modes[selected])
        self.changed()

    @Gtk.Template.Callback()
    def enabled_changed(self, *_: object) -> None:
        if self.updating:
            return
        self.controller.set_enabled(enabled=self.enabled.get_active())
        self.changed()

    @Gtk.Template.Callback()
    def scale_changed(self, *_: object) -> None:
        if self.updating:
            return
        try:
            scale = DisplayScale(self.scale.get_value())
        except ValueError as error:
            self.report_error(str(error) or "Invalid scale")
            return
        self.controller.set_scale(scale)
        self.changed()

    def rotation_changed(self, *_: object) -> None:
        if self.updating:
            return
        selected = self.rotation.get_selected()
        if not 0 <= selected < len(ROTATIONS):
            return
        self.controller.set_rotation(ROTATIONS[selected])
        self.changed()
