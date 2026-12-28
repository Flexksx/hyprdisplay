from dataclasses import dataclass

from core_model.display import (
    Display,
    DisplayKey,
    DisplayLookup,
    DisplayNotFound,
    DisplaySettings,
    UnsupportedDisplayMode,
)
from daemon.displays import hyprland


@dataclass(frozen=True, slots=True)
class DisplayConfigured:
    pass


type ConfigureDisplayOutcome = DisplayConfigured | DisplayNotFound | UnsupportedDisplayMode


def get_display(key: DisplayKey, *, hyprctl: str) -> DisplayLookup:
    setup = hyprland.read_display_setup(hyprctl)
    return setup[key]


def configure_display(
    key: DisplayKey,
    settings: DisplaySettings,
    *,
    hyprctl: str,
) -> ConfigureDisplayOutcome:
    display = get_display(key, hyprctl=hyprctl)
    if not isinstance(display, Display):
        return display

    configured = display.configure(settings)
    if isinstance(configured, UnsupportedDisplayMode):
        return configured

    hyprland.apply_displays((configured,), executable=hyprctl)
    return DisplayConfigured()
