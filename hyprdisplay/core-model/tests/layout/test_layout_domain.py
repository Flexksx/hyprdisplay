from dataclasses import replace

import pytest

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayMode,
    DisplayScale,
    DisplaySet,
    DisplaySetup,
    Position,
    RefreshRate,
    Rotation,
    UnsupportedDisplayMode,
)
from core_model.layout import ConnectedDisplaysChanged, DefaultLayoutKey, Layout
from core_model.layout.setup_policy import repositioned_layout


@pytest.mark.parametrize("mode_order", [(0, 1, 2), (2, 1, 0), (1, 0, 2)])
def test_connect_selects_highest_resolution_then_refresh_rate(
    display: Display, mode_order: tuple[int, int, int]
) -> None:
    high_resolution = DisplayMode(
        DisplayDimensionSize(2560), DisplayDimensionSize(1440), RefreshRate(60)
    )
    fastest = replace(high_resolution, refresh_rate=RefreshRate(144))
    modes = (fastest, display.settings.mode, high_resolution)
    display = replace(display, available_modes=tuple(modes[index] for index in mode_order))

    layout = Layout.capture(DefaultLayoutKey.KEY, (display,)).place_new_display(display)

    assert layout.display_set == DisplaySet((display.key,))
    assert layout.displays[display.key].mode == fastest
    assert layout.displays[display.key].position == Position(0, 0)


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
    mode = DisplayMode(DisplayDimensionSize(1920), DisplayDimensionSize(1080), RefreshRate(60))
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
    layout = Layout.capture(DefaultLayoutKey.KEY, (first, other_display))

    updated = layout.place_new_display(other_display)

    assert updated.displays[other_display.key].position == Position(expected_x, 0)
    assert updated.displays[other_display.key].rotation == Rotation.NORMAL
    assert updated.displays[other_display.key].scale == DisplayScale(1)
    assert layout.displays == {first.key: first.settings, other_display.key: other_display.settings}


def test_place_new_display_requires_an_available_mode(display: Display) -> None:
    with pytest.raises(ValueError, match="no available modes"):
        Layout.capture(DefaultLayoutKey.KEY, (display,)).place_new_display(
            replace(display, available_modes=())
        )


@pytest.mark.parametrize("position", [Position(-200, 300), Position(0, 0), Position(3000, -100)])
def test_reposition_changes_only_the_selected_display_position(
    display: Display, other_display: Display, position: Position
) -> None:
    updated = repositioned_layout(
        DisplaySetup((display, other_display)), (), other_display.connector, position
    )

    assert updated.displays[display.key] == display.settings
    assert updated.displays[other_display.key] == replace(other_display.settings, position=position)


def test_reposition_rejects_unknown_connector(display: Display, other_display: Display) -> None:
    with pytest.raises(ValueError, match="Unknown display"):
        repositioned_layout(DisplaySetup((display,)), (), other_display.connector, Position(100, 0))


def test_resolve_layout_rejects_a_different_display_set(
    display: Display, other_display: Display
) -> None:
    layout = Layout.capture(DefaultLayoutKey.KEY, (display,))
    current = DisplaySetup((other_display,))

    assert layout.resolve(current) == ConnectedDisplaysChanged()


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
    reconnected = replace(display, connector="DP-3")
    assert layout.resolve(DisplaySetup((other_display, reconnected))) == DisplaySetup(
        (
            other_display,
            replace(reconnected, settings=settings),
        )
    )


def test_layout_rejects_a_mode_the_connected_display_does_not_support(display: Display) -> None:
    unsupported = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=unsupported)
    layout = Layout(DefaultLayoutKey.KEY, ((display.key, settings),))

    assert layout.resolve(DisplaySetup((display,))) == UnsupportedDisplayMode(display.connector)
