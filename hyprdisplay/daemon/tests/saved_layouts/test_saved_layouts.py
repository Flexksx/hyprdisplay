from dataclasses import dataclass, field

import pytest

from core_model.display import Display, DisplaySetup
from core_model.layout import CustomLayoutKey, Layout
from daemon.application.layout.use_cases import delete_named, save_named


@dataclass
class NamedInMemory:
    layouts: list[Layout[CustomLayoutKey]] = field(default_factory=list)

    def read(self) -> list[Layout[CustomLayoutKey]]:
        return self.layouts.copy()

    def write(self, layouts: list[Layout[CustomLayoutKey]]) -> None:
        self.layouts = layouts


def test_named_layout_deletion_only_affects_the_connected_monitor_set(
    display: Display, other_display: Display
) -> None:
    key = CustomLayoutKey("Desk")
    other_desk = Layout.capture(key, (other_display,))
    store = NamedInMemory([Layout.capture(key, (display,)), other_desk])

    names = delete_named(
        key,
        load_display_setup=lambda: DisplaySetup((display,)),
        read_named=store.read,
        write_named=store.write,
    )

    assert names == ()
    assert store.layouts == [other_desk]


def test_save_rejects_a_named_layout_without_displays() -> None:
    store = NamedInMemory()

    with pytest.raises(ValueError, match="Connect a display"):
        save_named(
            Layout(CustomLayoutKey("Empty"), ()),
            load_display_setup=lambda: DisplaySetup(()),
            read_named=store.read,
            write_named=store.write,
        )

    assert store.layouts == []
