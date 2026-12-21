from dataclasses import dataclass, field

import pytest

from core.display import Display
from core.layout import Layout
from core.saved_layouts import NamedLayout
from core.saved_layouts.use_cases import delete, save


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

    names = delete(
        "Desk", connected=lambda: connected, read_named=store.read, write_named=store.write
    )

    assert names == ()
    assert store.layouts == [other_desk]


def test_save_rejects_a_named_layout_without_displays() -> None:
    store = NamedInMemory()

    with pytest.raises(ValueError, match="Connect a display"):
        save(
            "Empty",
            (),
            connected=lambda: Layout(()),
            read_named=store.read,
            write_named=store.write,
        )

    assert store.layouts == []
