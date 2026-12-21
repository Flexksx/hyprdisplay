from core.display import DisplayChange
from core.layout import Layout
from core.saved_layouts.model import NamedLayout
from core.saved_layouts.ports import ReadConnectedLayout, ReadNamedLayouts, WriteNamedLayouts


def names_for(current: Layout, *, read_named: ReadNamedLayouts) -> tuple[str, ...]:
    return _names_for(current, read_named())


def save(
    name: str,
    changes: tuple[DisplayChange, ...],
    *,
    connected: ReadConnectedLayout,
    read_named: ReadNamedLayouts,
    write_named: WriteNamedLayouts,
) -> None:
    layout = connected().with_changes(changes)
    named = NamedLayout.capture(name, layout)
    others = [item for item in read_named() if not item.matches(named.name, layout)]
    write_named([*others, named])


def load(
    name: str | None, *, connected: ReadConnectedLayout, read_named: ReadNamedLayouts
) -> Layout:
    current = connected()
    saved = _find(current, name, read_named())
    return saved.preview_for(current)


def delete(
    name: str | None,
    *,
    connected: ReadConnectedLayout,
    read_named: ReadNamedLayouts,
    write_named: WriteNamedLayouts,
) -> tuple[str, ...]:
    current = connected()
    layouts = read_named()
    layouts.remove(_find(current, name, layouts))
    write_named(layouts)
    return _names_for(current, layouts)


def _names_for(current: Layout, layouts: list[NamedLayout]) -> tuple[str, ...]:
    return tuple(sorted(item.name for item in layouts if current.matches_displays(item.layout)))


def _find(current: Layout, name: str | None, layouts: list[NamedLayout]) -> NamedLayout:
    for item in layouts:
        if item.matches(name, current):
            return item
    raise ValueError("Unknown layout for connected displays")
