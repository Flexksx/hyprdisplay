from dataclasses import dataclass, field, replace

import pytest

from core.display import Display, Position, RefreshRate, UnsupportedDisplayMode
from core.layout import ConnectedDisplays, ConnectedDisplaysChanged, Layout, LayoutDisplay
from core.layout.application.use_cases import LayoutApplied, apply, reposition


@dataclass
class RememberedInMemory:
    recent: list[Layout] = field(default_factory=list)

    def read(self) -> list[Layout]:
        return self.recent.copy()

    def write(self, layouts: list[Layout]) -> None:
        self.recent = layouts


def test_apply_rejects_replaced_display_before_running_effects(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    requested = Layout((LayoutDisplay(other_display.key, display.settings, True),))

    outcome = apply(
        requested,
        load_displays=lambda: [display],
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
    requested = Layout((LayoutDisplay(display.key, display.settings, False),))

    outcome = apply(
        requested,
        load_displays=lambda: [display],
        apply_displays=applied.append,
        read_remembered=store.read,
        write_remembered=store.write,
    )

    assert outcome == LayoutApplied()
    assert applied == [(replace(display, enabled=False),)]
    assert store.recent == [requested]


def test_apply_rejects_unsupported_mode_before_running_effects(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    mode = replace(display.settings.mode, refresh_rate=RefreshRate(165))
    settings = replace(display.settings, mode=mode)
    requested = Layout((LayoutDisplay(display.key, settings, True),))

    outcome = apply(
        requested,
        load_displays=lambda: [display],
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

    remembered = ConnectedDisplays.from_displays((display,)).capture_layout()
    store = RememberedInMemory(recent=[remembered])

    with pytest.raises(RuntimeError, match="Monitor vanished"):
        reposition(
            display.connector,
            Position(100, 0),
            load_displays=lambda: [display],
            apply_displays=reject,
            read_remembered=store.read,
            write_remembered=store.write,
        )

    assert store.recent == [remembered]
