from dataclasses import dataclass

from core_model.display import (
    Display,
    DisplayKey,
    DisplayLookup,
    DisplayNotFound,
    DisplaySettings,
    UnsupportedDisplayMode,
)
from daemon.application.display.ports import ApplyDisplays, LoadDisplaySetup


@dataclass(frozen=True, slots=True)
class DisplayConfigured:
    pass


type ConfigureDisplayOutcome = DisplayConfigured | DisplayNotFound | UnsupportedDisplayMode


def get_display(key: DisplayKey, *, load_display_setup: LoadDisplaySetup) -> DisplayLookup:
    setup = load_display_setup()
    return setup[key]


def configure_display(
    key: DisplayKey,
    settings: DisplaySettings,
    *,
    load_display_setup: LoadDisplaySetup,
    apply_displays: ApplyDisplays,
) -> ConfigureDisplayOutcome:
    display = get_display(key, load_display_setup=load_display_setup)
    if not isinstance(display, Display):
        return display

    configured = display.configure(settings)
    if isinstance(configured, UnsupportedDisplayMode):
        return configured

    apply_displays((configured,))
    return DisplayConfigured()
