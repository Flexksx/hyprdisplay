from collections.abc import Callable
from dataclasses import replace

import pytest

from core_model.display import (
    Display,
    DisplayNotFound,
    DisplaySetup,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
)


def test_with_settings_updates_only_targeted_displays(
    display: Display, other_display: Display, make_display: Callable[[str], Display]
) -> None:
    untargeted = make_display("third")
    configuration = DisplaySetup((display, untargeted, other_display))
    moved = replace(display.settings, position=Position(300, 120))
    disabled = replace(other_display.settings, enabled=False)

    updated = configuration.with_settings({other_display.key: disabled, display.key: moved})

    assert isinstance(updated, DisplaySetup)
    assert updated.displays == (
        replace(display, settings=moved),
        untargeted,
        replace(other_display, settings=disabled),
    )
    assert configuration.displays == (display, untargeted, other_display)


def test_with_settings_rejects_a_missing_display(display: Display, other_display: Display) -> None:
    configuration = DisplaySetup((display,))

    outcome = configuration.with_settings({other_display.key: other_display.settings})

    assert outcome == DisplayNotFound(other_display.key)


def test_display_setup_rejects_duplicate_keys(display: Display) -> None:
    duplicate = replace(display, connector="DP-3")

    with pytest.raises(ValueError, match="Duplicate display key"):
        DisplaySetup((display, duplicate))


def test_with_settings_rejects_a_batch_with_an_unsupported_mode(
    display: Display, other_display: Display
) -> None:
    configuration = DisplaySetup((display, other_display))
    moved = replace(display.settings, position=Position(300, 120))
    mode = replace(other_display.settings.mode, refresh_rate=RefreshRate(165))
    unsupported = replace(other_display.settings, mode=mode)

    outcome = configuration.with_settings({display.key: moved, other_display.key: unsupported})

    assert outcome == UnsupportedDisplayMode(other_display.connector)
    assert configuration.displays == (display, other_display)


def test_setup_includes_disabled_monitors(display: Display, other_display: Display) -> None:
    disabled = other_display.disable()
    setup = DisplaySetup((display, disabled))

    assert setup.displays == (display, disabled)
    assert setup[disabled.key] == disabled
