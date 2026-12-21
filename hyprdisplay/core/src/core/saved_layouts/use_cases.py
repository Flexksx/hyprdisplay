from core.display import DisplayChange
from core.layout import Layout
from core.saved_layouts.model import NamedLayout
from core.saved_layouts.ports import NamedLayoutStore, ReadConnectedLayout


class SavedLayouts:
    def __init__(self, *, connected: ReadConnectedLayout, store: NamedLayoutStore) -> None:
        self._connected = connected
        self._store = store

    def names_for(self, current: Layout) -> tuple[str, ...]:
        return _names_for(current, self._store.read())

    def save(self, name: str, changes: tuple[DisplayChange, ...]) -> None:
        layout = self._connected().with_changes(changes)
        named = NamedLayout.capture(name, layout)
        others = [item for item in self._store.read() if not item.matches(named.name, layout)]
        self._store.write([*others, named])

    def load(self, name: str | None) -> Layout:
        current = self._connected()
        saved = _find(current, name, self._store.read())
        return saved.preview_for(current)

    def delete(self, name: str | None) -> tuple[str, ...]:
        current = self._connected()
        layouts = self._store.read()
        layouts.remove(_find(current, name, layouts))
        self._store.write(layouts)
        return _names_for(current, layouts)


def _names_for(current: Layout, layouts: list[NamedLayout]) -> tuple[str, ...]:
    return tuple(sorted(item.name for item in layouts if current.matches_displays(item.layout)))


def _find(current: Layout, name: str | None, layouts: list[NamedLayout]) -> NamedLayout:
    for item in layouts:
        if item.matches(name, current):
            return item
    raise ValueError("Unknown layout for connected displays")
