from dataclasses import dataclass

from core.display import DisplayKey
from core.layout import Layout


@dataclass(frozen=True, slots=True)
class NamedLayout:
    name: str
    layout: Layout

    @classmethod
    def capture(cls, name: str, layout: Layout) -> NamedLayout:
        if not layout.displays:
            raise ValueError("Connect a display before saving a named layout")
        name = name.strip()
        if not name:
            raise ValueError("Layout name must not be empty")
        return cls(name, layout)

    def matches(self, name: str | None, display_keys: frozenset[DisplayKey]) -> bool:
        return self.name == name and self.layout.display_keys == display_keys
