from dataclasses import replace
from math import inf, nan

import pytest

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    Position,
    RefreshRate,
    Resolution,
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


@pytest.mark.parametrize("value", [0, -1, inf, -inf, nan])
def test_refresh_rate_requires_finite_positive_value(value: float) -> None:
    with pytest.raises(ValueError, match="Refresh rate must be finite and positive"):
        RefreshRate(value)


def test_resolution_orders_by_area_then_width() -> None:
    smaller = Resolution(DisplayDimensionSize(1280), DisplayDimensionSize(720))
    portrait = Resolution(DisplayDimensionSize(1080), DisplayDimensionSize(1920))
    landscape = Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080))
    assert smaller < portrait < landscape
    assert landscape > portrait > smaller


def test_applying_settings_preserves_display_key(display: Display) -> None:
    settings = replace(display.settings, position=Position(-100, 200))
    updated = display.configure(settings)
    assert isinstance(updated, Display)
    assert updated.settings == settings
    assert updated.key == display.key
    assert updated.available_modes == display.available_modes
    assert display.settings.position == Position(0, 0)


def test_refresh_rate_string_includes_unit() -> None:
    assert str(RefreshRate(60)) == "60Hz"
