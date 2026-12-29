from collections.abc import Callable

import pytest

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    DisplayMode,
    DisplayModes,
    DisplayScale,
    DisplaySettings,
    Position,
    RefreshRate,
    Resolution,
    Rotation,
)


@pytest.fixture
def make_display() -> Callable[[str], Display]:
    def make(serial: str) -> Display:
        mode = DisplayMode(
            Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080)), RefreshRate(60)
        )
        return Display(
            key=DisplayKey("Acme", "Panel", serial),
            settings=DisplaySettings(mode, Position(0, 0), DisplayScale(1), Rotation.NORMAL),
            available_modes=DisplayModes((mode,)),
            connector=serial,
        )

    return make


@pytest.fixture
def display(make_display: Callable[[str], Display]) -> Display:
    return make_display("first")


@pytest.fixture
def other_display(make_display: Callable[[str], Display]) -> Display:
    return make_display("second")
