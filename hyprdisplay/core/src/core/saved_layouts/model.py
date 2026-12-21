from dataclasses import dataclass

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

    def matches(self, name: str | None, current: Layout) -> bool:
        return self.name == name and current.matches_displays(self.layout)

    def preview_for(self, current: Layout) -> Layout:
        restored = current.restore(self.layout)
        for display in restored.displays:
            if display.settings.mode not in display.available_modes:
                raise ValueError(f"Saved mode unavailable for {display.connector}")
        return restored
