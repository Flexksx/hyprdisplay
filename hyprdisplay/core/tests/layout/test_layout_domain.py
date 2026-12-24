from dataclasses import replace

import pytest

from core.display import (
    Display,
    DisplayDimensionSize,
    DisplayMode,
    DisplayScale,
    Position,
    RefreshRate,
    Rotation,
)
from core.layout import ConnectedDisplays, Layout, LayoutDisplay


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

    layout = ConnectedDisplays.from_displays(()).connect(display)

    assert layout.display_keys == frozenset({display.key})
    assert layout.displays[0].settings.mode == fastest
    assert layout.displays[0].settings.position == Position(0, 0)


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
    layout = ConnectedDisplays.from_displays((first,))

    updated = layout.connect(other_display)

    assert updated.displays[1].settings.position == Position(expected_x, 0)
    assert updated.displays[1].settings.rotation == Rotation.NORMAL
    assert updated.displays[1].settings.scale == DisplayScale(1)
    assert layout.displays == (first,)


def test_connect_rejects_duplicate_key_and_missing_modes(display: Display) -> None:
    with pytest.raises(ValueError, match="already in the layout"):
        ConnectedDisplays.from_displays((display,)).connect(display)
    with pytest.raises(ValueError, match="no available modes"):
        ConnectedDisplays.from_displays(()).connect(replace(display, available_modes=()))


@pytest.mark.parametrize("position", [Position(-200, 300), Position(0, 0), Position(3000, -100)])
def test_reposition_changes_only_the_selected_display_position(
    display: Display, other_display: Display, position: Position
) -> None:
    layout = ConnectedDisplays.from_displays((display, other_display))

    updated = layout.reposition(other_display.connector, position)

    assert updated.displays[0] == display
    assert updated.displays[1] == replace(
        other_display, settings=replace(other_display.settings, position=position)
    )


def test_reposition_rejects_unknown_connector(display: Display, other_display: Display) -> None:
    with pytest.raises(ValueError, match="Unknown display"):
        ConnectedDisplays.from_displays((display,)).reposition(
            other_display.connector, Position(100, 0)
        )


def test_connected_displays_reject_duplicate_keys(display: Display) -> None:
    with pytest.raises(ValueError, match="duplicate keys"):
        ConnectedDisplays.from_displays((display, replace(display, connector="DP-2")))


def test_layout_rejects_duplicate_display_keys(display: Display) -> None:
    configuration = LayoutDisplay(display.key, display.settings, display.enabled)

    with pytest.raises(ValueError, match="duplicate display keys"):
        Layout((configuration, configuration))


def test_layout_matches_live_monitors_by_key_regardless_of_order_and_connector(
    display: Display, other_display: Display
) -> None:
    layout = Layout(
        (
            LayoutDisplay(display.key, replace(display.settings, position=Position(100, 0)), False),
            LayoutDisplay(other_display.key, other_display.settings, True),
        )
    )
    reconnected = replace(display, connector="DP-3")
    current = ConnectedDisplays.from_displays((other_display, reconnected))

    updated = current.with_layout(layout)

    assert updated.displays == (
        other_display,
        replace(reconnected, settings=layout.displays[0].settings, enabled=False),
    )


def test_layout_rejects_a_mode_the_connected_display_does_not_support(display: Display) -> None:
    unsupported = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=unsupported)
    layout = Layout((LayoutDisplay(display.key, settings, True),))

    with pytest.raises(ValueError, match="Invalid mode"):
        ConnectedDisplays.from_displays((display,)).with_layout(layout)
