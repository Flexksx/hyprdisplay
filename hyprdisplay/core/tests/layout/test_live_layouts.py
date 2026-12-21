from dataclasses import dataclass, field, replace

import pytest

from core.display import Display, DisplayChange, Position
from core.layout import Layout
from core.layout.use_cases import LiveLayouts


@dataclass
class RememberedInMemory:
    recent: list[Layout] = field(default_factory=list)

    def read(self) -> list[Layout]:
        return self.recent.copy()

    def write(self, layouts: list[Layout]) -> None:
        self.recent = layouts


def display_change(display: Display, x: int) -> DisplayChange:
    return DisplayChange(
        connector=display.connector,
        identity=display.identity,
        mode=display.settings.mode,
        position=Position(x, 0),
    )


def test_apply_rejects_replaced_display_before_running_effects(
    display: Display, other_display: Display
) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    layouts = LiveLayouts(
        load_displays=lambda: [display], apply_displays=applied.append, remembered=store
    )
    change = replace(display_change(display, 100), identity=other_display.identity)

    with pytest.raises(ValueError, match="Display changed"):
        layouts.apply((change,))

    assert applied == []
    assert store.recent == []


def test_apply_rejects_all_disabled_displays_before_running_effects(display: Display) -> None:
    applied: list[tuple[Display, ...]] = []
    store = RememberedInMemory()
    layouts = LiveLayouts(
        load_displays=lambda: [display], apply_displays=applied.append, remembered=store
    )
    change = replace(display_change(display, 100), enabled=False)

    with pytest.raises(ValueError, match="At least one monitor must remain enabled"):
        layouts.apply((change,))

    assert applied == []
    assert store.recent == []


def test_reposition_does_not_remember_a_layout_the_compositor_rejects(display: Display) -> None:
    def reject(_displays: tuple[Display, ...]) -> None:
        raise RuntimeError("Monitor vanished")

    store = RememberedInMemory(recent=[Layout((display,))])
    layouts = LiveLayouts(load_displays=lambda: [display], apply_displays=reject, remembered=store)

    with pytest.raises(RuntimeError, match="Monitor vanished"):
        layouts.reposition(display.connector, Position(100, 0))

    assert store.recent == [Layout((display,))]
