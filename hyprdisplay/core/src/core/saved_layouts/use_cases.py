from core.layout import ConnectedDisplays, Layout
from core.saved_layouts.model import NamedLayout
from core.saved_layouts.ports import ReadConnectedDisplays, ReadNamedLayouts, WriteNamedLayouts


def names_for(current: ConnectedDisplays, *, read_named: ReadNamedLayouts) -> tuple[str, ...]:
    return _names_for(current, read_named())


def save(
    name: str,
    layout: Layout,
    *,
    connected: ReadConnectedDisplays,
    read_named: ReadNamedLayouts,
    write_named: WriteNamedLayouts,
) -> None:
    connected().with_layout(layout)
    named = NamedLayout.capture(name, layout)
    others = [item for item in read_named() if not item.matches(named.name, layout.display_keys)]
    write_named([*others, named])


def load(
    name: str | None, *, connected: ReadConnectedDisplays, read_named: ReadNamedLayouts
) -> ConnectedDisplays:
    current = connected()
    saved = _find(current, name, read_named())
    return current.with_layout(saved.layout)


def delete(
    name: str | None,
    *,
    connected: ReadConnectedDisplays,
    read_named: ReadNamedLayouts,
    write_named: WriteNamedLayouts,
) -> tuple[str, ...]:
    current = connected()
    layouts = read_named()
    layouts.remove(_find(current, name, layouts))
    write_named(layouts)
    return _names_for(current, layouts)


def _names_for(current: ConnectedDisplays, layouts: list[NamedLayout]) -> tuple[str, ...]:
    display_keys = current.display_keys
    return tuple(sorted(item.name for item in layouts if item.layout.display_keys == display_keys))


def _find(current: ConnectedDisplays, name: str | None, layouts: list[NamedLayout]) -> NamedLayout:
    display_keys = current.display_keys
    for item in layouts:
        if item.matches(name, display_keys):
            return item
    raise ValueError("Unknown layout for connected displays")
