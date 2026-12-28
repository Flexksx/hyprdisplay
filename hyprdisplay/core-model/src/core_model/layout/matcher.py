from collections.abc import Iterable

from core_model.display import DisplaySet
from core_model.layout.key import CustomLayoutKey, LayoutKey
from core_model.layout.layout import Layout


def find_layout[Key: LayoutKey](
    key: LayoutKey, display_set: DisplaySet, layouts: Iterable[Layout[Key]]
) -> Layout[Key] | None:
    matches = (
        layout for layout in layouts if layout.key == key and layout.display_set == display_set
    )
    return next(matches, None)


def layout_names(
    display_set: DisplaySet, layouts: Iterable[Layout[CustomLayoutKey]]
) -> tuple[str, ...]:
    return tuple(sorted(layout.key.name for layout in layouts if layout.display_set == display_set))
