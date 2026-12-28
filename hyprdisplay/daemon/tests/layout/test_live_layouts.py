from dataclasses import dataclass, field, replace

import pytest

from core_model.display import (
    Display,
    DisplaySetup,
    Position,
    RefreshRate,
    UnsupportedDisplayMode,
)
from core_model.layout import ConnectedDisplaysChanged, DefaultLayoutKey, Layout
from daemon.application.layout.use_cases import LayoutApplied, apply, reposition


@dataclass
class RememberedInMemory:
    recent: list[Layout[DefaultLayoutKey]] = field(default_factory=list)

    def read(self) -> list[Layout[DefaultLayoutKey]]:
        return self.recent.copy()

    def write(self, layouts: list[Layout[DefaultLayoutKey]]) -> None:
        self.recent = layouts


def test_apply_rejects_replaced_display_before_running_effects(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    requested = Layout(DefaultLayoutKey.KEY, ((other_display.key, display.settings),))

    outcome = apply(
        requested,
        load_display_setup=lambda: DisplaySetup((display,)),
        apply_displays=applied.append,
        read_remembered=store.read,
        write_remembered=store.write,
    )

    assert outcome == ConnectedDisplaysChanged()
    assert applied == []
    assert store.recent == []


def test_apply_can_disable_all_displays(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    requested = Layout.capture(DefaultLayoutKey.KEY, (display.disable(),))

    outcome = apply(
        requested,
        load_display_setup=lambda: DisplaySetup((display,)),
        apply_displays=applied.append,
        read_remembered=store.read,
        write_remembered=store.write,
    )

    assert outcome == LayoutApplied()
    assert applied == [(display.disable(),)]
    assert store.recent == [requested]


def test_apply_rejects_unsupported_mode_before_running_effects(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    mode = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=mode)
    requested = Layout(DefaultLayoutKey.KEY, ((display.key, settings),))

    outcome = apply(
        requested,
        load_display_setup=lambda: DisplaySetup((display,)),
        apply_displays=applied.append,
        read_remembered=store.read,
        write_remembered=store.write,
    )

    assert outcome == UnsupportedDisplayMode(display.connector)
    assert applied == []
    assert store.recent == []


def test_reposition_does_not_remember_a_layout_the_compositor_rejects(display: Display) -> None:
    def reject(_displays: tuple[Display, ...]) -> None:
        raise RuntimeError("Monitor vanished")

    remembered = Layout.capture(DefaultLayoutKey.KEY, (display,))
    store = RememberedInMemory(recent=[remembered])

    with pytest.raises(RuntimeError, match="Monitor vanished"):
        reposition(
            display.connector,
            Position(100, 0),
            load_display_setup=lambda: DisplaySetup((display,)),
            apply_displays=reject,
            read_remembered=store.read,
            write_remembered=store.write,
        )

    assert store.recent == [remembered]


def test_apply_leaves_displays_untouched_when_remembered_layouts_cannot_be_read(
    display: Display,
) -> None:
    def read_failed() -> list[Layout[DefaultLayoutKey]]:
        raise OSError("Cannot read remembered layouts")

    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    requested = Layout.capture(DefaultLayoutKey.KEY, (display.disable(),))

    with pytest.raises(OSError, match="Cannot read remembered layouts"):
        apply(
            requested,
            load_display_setup=lambda: DisplaySetup((display,)),
            apply_displays=applied.append,
            read_remembered=read_failed,
            write_remembered=store.write,
        )

    assert applied == []
    assert store.recent == []
