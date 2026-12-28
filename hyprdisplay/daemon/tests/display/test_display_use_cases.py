from dataclasses import replace

from core_model.display import (
    Display,
    DisplayNotFound,
    DisplaySetup,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
)
from daemon.application.display.use_cases import (
    DisplayConfigured,
    configure_display,
    get_display,
)


def test_get_display_finds_a_disabled_monitor_by_key(
    display: Display, other_display: Display
) -> None:
    reconnected = replace(display.disable(), connector="DP-3")

    current = get_display(
        display.key, load_display_setup=lambda: DisplaySetup((other_display, reconnected))
    )

    assert current == reconnected


def test_configure_display_updates_only_the_requested_monitor(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    reconnected = replace(display, connector="DP-3")
    settings = replace(reconnected.settings, position=Position(300, 120), enabled=False)

    outcome = configure_display(
        display.key,
        settings,
        load_display_setup=lambda: DisplaySetup((other_display, reconnected)),
        apply_displays=applied.append,
    )

    assert outcome == DisplayConfigured()
    assert applied == [(replace(reconnected, settings=settings),)]


def test_configure_display_can_disable_the_last_enabled_monitor(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    disabled = other_display.disable()

    configure_display(
        display.key,
        replace(display.settings, enabled=False),
        load_display_setup=lambda: DisplaySetup((display, disabled)),
        apply_displays=applied.append,
    )

    assert applied == [(display.disable(),)]


def test_configure_display_rejects_an_unsupported_mode(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    unsupported = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=unsupported)

    outcome = configure_display(
        display.key,
        settings,
        load_display_setup=lambda: DisplaySetup((display,)),
        apply_displays=applied.append,
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []


def test_get_display_rejects_a_key_for_a_disconnected_monitor(
    display: Display, other_display: Display
) -> None:
    outcome = get_display(display.key, load_display_setup=lambda: DisplaySetup((other_display,)))

    assert outcome == DisplayNotFound(display.key)


def test_configure_display_returns_not_found_without_applying_changes(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []

    outcome = configure_display(
        display.key,
        display.settings,
        load_display_setup=lambda: DisplaySetup(()),
        apply_displays=applied.append,
    )

    assert outcome == DisplayNotFound(display.key)
    assert applied == []
