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
    DisplaySetup,
    Position,
    RefreshRate,
    Resolution,
    Rotation,
)
from daemon.displays import hyprland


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


@pytest.fixture
def record_display_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> Callable[[tuple[Display, ...]], list[tuple[Display, ...]]]:
    def record(current: tuple[Display, ...]) -> list[tuple[Display, ...]]:
        applied: list[tuple[Display, ...]] = []

        def apply(displays: tuple[Display, ...], *, executable: str) -> None:
            applied.append(displays)

        monkeypatch.setattr(
            hyprland, "read_display_setup", lambda _executable: DisplaySetup(current)
        )
        monkeypatch.setattr(hyprland, "apply_displays", apply)
        return applied

    return record
