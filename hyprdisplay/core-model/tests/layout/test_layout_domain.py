from dataclasses import replace

import pytest

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayMode,
    DisplayModes,
    DisplayScale,
    DisplaySet,
    DisplaySetup,
    NoDisplayModes,
    Position,
    RefreshRate,
    Resolution,
    Rotation,
    UnsupportedDisplayMode,
)
from core_model.layout import (
    ConnectedDisplaysChanged,
    DefaultLayoutKey,
    DisplayAdded,
    KeepCurrentSetup,
    Layout,
    capture_layout,
    decide_layout_after_setup_change,
    place_new_display,
    repositioned_layout,
    resolve_layout,
)


@pytest.mark.parametrize("mode_order", [(0, 1, 2), (2, 1, 0), (1, 0, 2)])
def test_connect_selects_highest_resolution_then_refresh_rate(
    display: Display, mode_order: tuple[int, int, int]
) -> None:
    high_resolution = DisplayMode(
        Resolution(DisplayDimensionSize(2560), DisplayDimensionSize(1440)), RefreshRate(60)
    )
    fastest = replace(high_resolution, refresh_rate=RefreshRate(144))
    modes = (fastest, display.settings.mode, high_resolution)
    first, second, third = mode_order
    display = replace(
        display, available_modes=DisplayModes((modes[first], modes[second], modes[third]))
    )

    layout = place_new_display(capture_layout(DefaultLayoutKey.KEY, (display,)), display)

    assert isinstance(layout, Layout)
    assert layout.display_set == DisplaySet(frozenset((display.key,)))
    assert layout.settings_by_display[display.key].mode == fastest
    assert layout.settings_by_display[display.key].position == Position(0, 0)


@pytest.mark.parametrize(
    "rotation, scale, expected_x",
    [
        (Rotation.NORMAL, 1.0, 2020),
        (Rotation.CLOCKWISE_90, 1.0, 1180),
        (Rotation.CLOCKWISE_180, 1.5, 1380),
        (Rotation.CLOCKWISE_270, 1.5, 820),
        (Rotation.NORMAL, 1.3, 1577),
    ],
)
def test_connect_places_display_after_rotated_scaled_displays(
    display: Display, other_display: Display, rotation: Rotation, scale: float, expected_x: int
) -> None:
    mode = DisplayMode(
        Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080)), RefreshRate(60)
    )
    first = replace(
        display,
        settings=replace(
            display.settings,
            mode=mode,
            position=Position(100, 50),
            rotation=rotation,
            scale=DisplayScale(scale),
        ),
    )
    layout = capture_layout(DefaultLayoutKey.KEY, (first, other_display))

    updated = place_new_display(layout, other_display)

    assert isinstance(updated, Layout)
    assert updated.settings_by_display[other_display.key].position == Position(expected_x, 0)
    assert updated.settings_by_display[other_display.key].rotation == Rotation.NORMAL
    assert updated.settings_by_display[other_display.key].scale == DisplayScale(1)
    assert layout.settings_by_display == {
        first.key: first.settings,
        other_display.key: other_display.settings,
    }


def test_connect_without_available_modes_keeps_current_setup(display: Display) -> None:
    setup = DisplaySetup((replace(display, available_modes=NoDisplayModes()),))

    decision = decide_layout_after_setup_change(setup, (), DisplayAdded(display.key))

    assert decision == KeepCurrentSetup()


@pytest.mark.parametrize("position", [Position(-200, 300), Position(0, 0), Position(3000, -100)])
def test_reposition_changes_only_the_selected_display_position(
    display: Display, other_display: Display, position: Position
) -> None:
    updated = repositioned_layout(
        DisplaySetup((display, other_display)), (), other_display.connector, position
    )

    assert updated.settings_by_display[display.key] == display.settings
    assert updated.settings_by_display[other_display.key] == replace(
        other_display.settings, position=position
    )


def test_reposition_rejects_unknown_connector(display: Display, other_display: Display) -> None:
    with pytest.raises(ValueError, match="Unknown display"):
        repositioned_layout(DisplaySetup((display,)), (), other_display.connector, Position(100, 0))


def test_resolve_layout_rejects_a_different_display_set(
    display: Display, other_display: Display
) -> None:
    layout = capture_layout(DefaultLayoutKey.KEY, (display,))
    current = DisplaySetup((other_display,))

    assert resolve_layout(layout, current) == ConnectedDisplaysChanged()


def test_layout_rejects_duplicate_display_keys(display: Display) -> None:
    configuration = (display.key, display.settings)

    with pytest.raises(ValueError, match="duplicate display keys"):
        Layout(DefaultLayoutKey.KEY, (configuration, configuration))


def test_layout_matches_live_monitors_by_key_regardless_of_order_and_connector(
    display: Display, other_display: Display
) -> None:
    settings = replace(display.settings, position=Position(100, 0), enabled=False)
    layout = Layout(
        DefaultLayoutKey.KEY, ((display.key, settings), (other_display.key, other_display.settings))
    )
    reconnected: Display = replace(display, connector="DP-3")
    current: DisplaySetup = DisplaySetup((other_display, reconnected))

    resolved = resolve_layout(layout, current)

    assert isinstance(resolved, DisplaySetup)
    assert tuple(resolved.values()) == (
        other_display,
        replace(reconnected, settings=settings),
    )
    assert current[display.key] == reconnected


def test_layout_rejects_a_batch_with_an_unsupported_mode(
    display: Display, other_display: Display
) -> None:
    current: DisplaySetup = DisplaySetup((display, other_display))
    moved = replace(display.settings, position=Position(300, 120))
    unsupported = replace(other_display.settings.mode, refresh_rate=RefreshRate(165))
    layout = Layout(
        DefaultLayoutKey.KEY,
        (
            (display.key, moved),
            (other_display.key, replace(other_display.settings, mode=unsupported)),
        ),
    )

    assert resolve_layout(layout, current) == UnsupportedDisplayMode(other_display.connector)
    assert tuple(current.values()) == (display, other_display)
