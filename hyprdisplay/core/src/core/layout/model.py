from dataclasses import dataclass, replace
from math import ceil

from core.display import (
    Display,
    DisplayChange,
    DisplayIdentity,
    DisplayScale,
    DisplaySettings,
    Position,
    Rotation,
)


@dataclass(frozen=True, slots=True)
class Layout:
    displays: tuple[Display, ...]

    @classmethod
    def from_connected_displays(cls, displays: tuple[Display, ...]) -> Layout:
        layout = cls(displays)
        if len(layout.identity) != len(displays):
            raise ValueError("Connected displays have duplicate identities")
        return layout

    @property
    def identity(self) -> frozenset[DisplayIdentity]:
        return frozenset(display.identity for display in self.displays)

    def matches_displays(self, other: Layout) -> bool:
        return len(self.displays) == len(other.displays) and self.identity == other.identity

    def require_enabled_display(self) -> None:
        if self.displays and not any(display.enabled for display in self.displays):
            raise ValueError("At least one monitor must remain enabled")

    def with_changes(self, changes: tuple[DisplayChange, ...]) -> Layout:
        by_connector = {display.connector: display for display in self.displays}
        connectors = {change.connector for change in changes}
        if len(changes) != len(self.displays) or connectors != by_connector.keys():
            raise ValueError("Display list has changed; refresh and try again")
        return Layout(
            tuple(by_connector[change.connector].reconfigure(change) for change in changes)
        )

    def restore(self, saved: Layout) -> Layout:
        previous = self._match_saved_displays(saved)
        return Layout(
            tuple(
                replace(display, settings=prior.settings, enabled=prior.enabled)
                for display, prior in previous
            )
        )

    def remember_disabled_settings(self, saved: Layout) -> Layout:
        previous = self._match_saved_displays(saved)
        return Layout(
            tuple(display.remember_disabled_settings(prior) for display, prior in previous)
        )

    def _match_saved_displays(self, saved: Layout) -> tuple[tuple[Display, Display], ...]:
        if not self.matches_displays(saved):
            raise ValueError("Saved layout does not match connected displays")
        by_identity = {display.identity: display for display in saved.displays}
        return tuple((display, by_identity[display.identity]) for display in self.displays)

    def place_new_display(self, connector: str) -> Layout:
        connected = next((item for item in self.displays if item.connector == connector), None)
        if connected is None:
            raise ValueError(f"Connected display unavailable: {connector}")
        others = Layout(tuple(display for display in self.displays if display != connected))
        return others.connect(connected)

    def connect(self, display: Display) -> Layout:
        if display.identity in self.identity:
            raise ValueError("Display is already in the layout")
        x = max((item.settings.right_edge for item in self.displays), default=0)
        settings = DisplaySettings(
            display.preferred_mode, Position(ceil(x), 0), DisplayScale(1), Rotation.NORMAL
        )
        return Layout((*self.displays, display.apply_settings(settings)))

    def reposition(self, connector: str, position: Position) -> Layout:
        display = next((item for item in self.displays if item.connector == connector), None)
        if display is None:
            raise ValueError(f"Unknown display: {connector}")
        moved = display.apply_settings(replace(display.settings, position=position))
        return Layout(
            tuple(moved if item.identity == moved.identity else item for item in self.displays)
        )
