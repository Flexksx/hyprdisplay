from dataclasses import dataclass, field

import pytest

from core.display import Display
from core.layout import Layout
from core.saved_layouts import NamedLayout
from core.saved_layouts.use_cases import SavedLayouts


@dataclass
class NamedInMemory:
    layouts: list[NamedLayout] = field(default_factory=list)

    def read(self) -> list[NamedLayout]:
        return self.layouts.copy()

    def write(self, layouts: list[NamedLayout]) -> None:
        self.layouts = layouts


def test_named_layout_deletion_only_affects_the_connected_monitor_set(
    display: Display, other_display: Display
) -> None:
    connected = Layout((display,))
    other_desk = NamedLayout("Desk", Layout((other_display,)))
    store = NamedInMemory([NamedLayout("Desk", connected), other_desk])
    layouts = SavedLayouts(connected=lambda: connected, store=store)

    names = layouts.delete("Desk")

    assert names == ()
    assert store.layouts == [other_desk]


def test_save_rejects_a_named_layout_without_displays() -> None:
    store = NamedInMemory()
    layouts = SavedLayouts(connected=lambda: Layout(()), store=store)

    with pytest.raises(ValueError, match="Connect a display"):
        layouts.save("Empty", ())

    assert store.layouts == []
