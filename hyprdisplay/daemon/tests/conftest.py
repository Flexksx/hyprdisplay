from collections.abc import Callable

import pytest
from hyprdisplay_core import DisplayScale, Rotation

from hyprdisplay_daemon.display.domain import (
    Display,
    DisplayDimensionSize,
    DisplayIdentity,
    DisplayMode,
    DisplaySettings,
    Position,
    RefreshRate,
)


@pytest.fixture
def make_display() -> Callable[[str], Display]:
    def make(serial: str) -> Display:
        mode = DisplayMode(DisplayDimensionSize(1920), DisplayDimensionSize(1080), RefreshRate(60))
        return Display(
            identity=DisplayIdentity("Acme", "Panel", serial),
            settings=DisplaySettings(mode, Position(0, 0), DisplayScale(1), Rotation.NORMAL),
            available_modes=(mode,),
            connector=serial,
        )

    return make


@pytest.fixture
def display(make_display: Callable[[str], Display]) -> Display:
    return make_display("first")


@pytest.fixture
def other_display(make_display: Callable[[str], Display]) -> Display:
    return make_display("second")
