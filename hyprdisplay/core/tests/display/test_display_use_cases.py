from dataclasses import replace

from core.display import (
    AmbiguousDisplayKey,
    Display,
    DisplayNotFound,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
)
from core.display.application.use_cases import (
    DisplayConfigured,
    configure_display,
    get_display,
    list_connected_displays,
)


def test_list_connected_displays_includes_disabled_monitors(
    display: Display, other_display: Display
) -> None:
    disabled = replace(other_display, enabled=False)

    configuration = list_connected_displays(load_displays=lambda: [display, disabled])

    assert configuration.displays == (display, disabled)
    assert configuration[disabled.key] == disabled


def test_get_display_finds_a_disabled_monitor_by_key(
    display: Display, other_display: Display
) -> None:
    reconnected = replace(display, connector="DP-3", enabled=False)

    current = get_display(display.key, load_displays=lambda: [other_display, reconnected])

    assert current == reconnected


def test_configure_display_updates_only_the_requested_monitor(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    reconnected = replace(display, connector="DP-3")
    settings = replace(reconnected.settings, position=Position(300, 120))

    outcome = configure_display(
        display.key,
        settings,
        enabled=False,
        load_displays=lambda: [other_display, reconnected],
        apply_displays=applied.append,
    )

    assert outcome == DisplayConfigured()
    assert applied == [(replace(reconnected, settings=settings, enabled=False),)]


def test_configure_display_can_disable_the_last_enabled_monitor(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    disabled = replace(other_display, enabled=False)

    configure_display(
        display.key,
        display.settings,
        enabled=False,
        load_displays=lambda: [display, disabled],
        apply_displays=applied.append,
    )

    assert applied == [(replace(display, enabled=False),)]


def test_configure_display_rejects_an_unsupported_mode(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    unsupported = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=unsupported)

    outcome = configure_display(
        display.key,
        settings,
        enabled=True,
        load_displays=lambda: [display],
        apply_displays=applied.append,
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []


def test_get_display_rejects_a_key_for_a_disconnected_monitor(
    display: Display, other_display: Display
) -> None:
    outcome = get_display(display.key, load_displays=lambda: [other_display])

    assert outcome == DisplayNotFound(display.key)


def test_configure_display_returns_not_found_without_applying_changes(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []

    outcome = configure_display(
        display.key,
        display.settings,
        enabled=True,
        load_displays=lambda: [],
        apply_displays=applied.append,
    )

    assert outcome == DisplayNotFound(display.key)
    assert applied == []


def test_configure_display_rejects_an_ambiguous_key(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    duplicate = replace(display, connector="DP-3")

    outcome = configure_display(
        display.key,
        display.settings,
        enabled=True,
        load_displays=lambda: [display, duplicate],
        apply_displays=applied.append,
    )

    assert outcome == AmbiguousDisplayKey(display.key)
    assert applied == []
