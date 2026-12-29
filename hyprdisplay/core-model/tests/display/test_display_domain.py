from dataclasses import replace
from math import inf, nan

import pytest

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    DisplayMode,
    DisplayModes,
    Position,
    RefreshRate,
    Resolution,
    best_mode,
    configure_display,
)


@pytest.mark.parametrize("parts", [("", "", ""), (" ", "\t", " ")])
def test_display_key_rejects_empty_values(parts: tuple[str, str, str]) -> None:
    with pytest.raises(ValueError, match="key must not be empty"):
        DisplayKey(*parts)


@pytest.mark.parametrize("parts", [("Acme", "", ""), ("", "Panel", ""), ("", "", "1")])
def test_display_key_accepts_any_nonempty_component(parts: tuple[str, str, str]) -> None:
    assert DisplayKey(*parts)


def test_display_dimensions_reject_negative_values() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        DisplayDimensionSize(-1)
    assert DisplayDimensionSize(0).value == 0


def test_display_dimensions_order_by_size() -> None:
    assert DisplayDimensionSize(720) < DisplayDimensionSize(1080)


def test_resolutions_order_by_width_then_height() -> None:
    narrower = Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080))
    wider = Resolution(DisplayDimensionSize(2048), DisplayDimensionSize(720))
    taller = Resolution(DisplayDimensionSize(2048), DisplayDimensionSize(900))

    assert sorted((taller, narrower, wider)) == [narrower, wider, taller]


@pytest.mark.parametrize("value", [0, -1, inf, -inf, nan])
def test_refresh_rate_requires_finite_positive_value(value: float) -> None:
    with pytest.raises(ValueError, match="Refresh rate must be finite and positive"):
        RefreshRate(value)


def test_best_mode_prioritizes_width_then_height_before_refresh_rate() -> None:
    narrower: DisplayMode = DisplayMode(
        Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080)), RefreshRate(144)
    )
    shorter: DisplayMode = DisplayMode(
        Resolution(DisplayDimensionSize(2048), DisplayDimensionSize(720)), RefreshRate(144)
    )
    taller: DisplayMode = DisplayMode(
        Resolution(DisplayDimensionSize(2048), DisplayDimensionSize(900)), RefreshRate(60)
    )
    assert best_mode(DisplayModes((narrower, shorter, taller))) == taller


def test_modes_sort_by_resolution_then_refresh_rate() -> None:
    full_hd: Resolution = Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080))
    quad_hd: Resolution = Resolution(DisplayDimensionSize(2560), DisplayDimensionSize(1440))
    full_hd_fast: DisplayMode = DisplayMode(full_hd, RefreshRate(144))
    full_hd_slow: DisplayMode = DisplayMode(full_hd, RefreshRate(60))
    quad_hd_fast: DisplayMode = DisplayMode(quad_hd, RefreshRate(144))
    quad_hd_slow: DisplayMode = DisplayMode(quad_hd, RefreshRate(60))

    assert sorted((full_hd_fast, quad_hd_slow, full_hd_slow, quad_hd_fast), reverse=True) == [
        quad_hd_fast,
        quad_hd_slow,
        full_hd_fast,
        full_hd_slow,
    ]
    assert full_hd_fast < quad_hd_slow
    assert quad_hd_fast > quad_hd_slow


def test_applying_settings_preserves_display_key(display: Display) -> None:
    settings = replace(display.settings, position=Position(-100, 200))
    updated = configure_display(display, settings)
    assert isinstance(updated, Display)
    assert updated.settings == settings
    assert updated.key == display.key
    assert updated.available_modes == display.available_modes
    assert display.settings.position == Position(0, 0)


def test_refresh_rate_string_includes_unit() -> None:
    assert str(RefreshRate(60)) == "60Hz"
