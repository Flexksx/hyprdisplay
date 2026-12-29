from collections.abc import Callable
from dataclasses import replace

from core_model.display import (
    Display,
    DisplayNotFound,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
    disable_display,
)
from daemon.displays.service import (
    DisplayConfigured,
    configure_display,
    get_display,
)


def test_get_display_finds_a_disabled_monitor_by_key(
    display: Display,
    other_display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    reconnected = replace(disable_display(display), connector="DP-3")

    record_display_changes((other_display, reconnected))

    current = get_display(display.key, hyprctl="hyprctl")

    assert current == reconnected


def test_configure_display_updates_only_the_requested_monitor(
    display: Display,
    other_display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    reconnected = replace(display, connector="DP-3")
    settings = replace(reconnected.settings, position=Position(300, 120), enabled=False)

    applied = record_display_changes((other_display, reconnected))

    outcome = configure_display(
        display.key,
        settings,
        hyprctl="hyprctl",
    )

    assert outcome == DisplayConfigured()
    assert applied == [(replace(reconnected, settings=settings),)]


def test_configure_display_can_disable_the_last_enabled_monitor(
    display: Display,
    other_display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    disabled = disable_display(other_display)

    applied = record_display_changes((display, disabled))

    configure_display(
        display.key,
        replace(display.settings, enabled=False),
        hyprctl="hyprctl",
    )

    assert applied == [(disable_display(display),)]


def test_configure_display_rejects_an_unsupported_mode(
    display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    unsupported = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=unsupported)

    applied = record_display_changes((display,))

    outcome = configure_display(
        display.key,
        settings,
        hyprctl="hyprctl",
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []


def test_get_display_rejects_a_key_for_a_disconnected_monitor(
    display: Display,
    other_display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    record_display_changes((other_display,))

    outcome = get_display(display.key, hyprctl="hyprctl")

    assert outcome == DisplayNotFound(display.key)


def test_configure_display_returns_not_found_without_applying_changes(
    display: Display,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    applied = record_display_changes(())

    outcome = configure_display(
        display.key,
        display.settings,
        hyprctl="hyprctl",
    )

    assert outcome == DisplayNotFound(display.key)
    assert applied == []
