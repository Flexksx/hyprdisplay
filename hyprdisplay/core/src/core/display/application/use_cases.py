from dataclasses import dataclass

from core.display.application.ports import ApplyDisplays, LoadDisplays
from core.display.domain.display import Display, DisplayKey, UnsupportedDisplayMode
from core.display.domain.display_configuration import (
    DisplayConfiguration,
    DisplayLookup,
    DisplayLookupFailure,
)
from core.display.domain.display_settings import DisplaySettings


@dataclass(frozen=True, slots=True)
class DisplayConfigured:
    pass


type ConfigureDisplayOutcome = DisplayConfigured | DisplayLookupFailure | UnsupportedDisplayMode


def list_connected_displays(*, load_displays: LoadDisplays) -> DisplayConfiguration:
    return DisplayConfiguration(load_displays())


def get_display(key: DisplayKey, *, load_displays: LoadDisplays) -> DisplayLookup:
    configuration = list_connected_displays(load_displays=load_displays)
    return configuration[key]


def configure_display(
    key: DisplayKey,
    settings: DisplaySettings,
    *,
    enabled: bool,
    load_displays: LoadDisplays,
    apply_displays: ApplyDisplays,
) -> ConfigureDisplayOutcome:
    display = get_display(key, load_displays=load_displays)
    if not isinstance(display, Display):
        return display

    configured = display.configure(settings, enabled=enabled)
    if isinstance(configured, UnsupportedDisplayMode):
        return configured

    apply_displays((configured,))
    return DisplayConfigured()
