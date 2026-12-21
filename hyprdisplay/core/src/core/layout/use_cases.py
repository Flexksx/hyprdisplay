from enum import Enum, auto

from core.display import Display, DisplayChange, Position
from core.layout.model import Layout
from core.layout.ports import ApplyDisplays, LoadDisplays, RememberedLayouts


class StartupAction(Enum):
    NO_DISPLAYS = auto()
    SAVED = auto()
    RESTORED = auto()


class LiveLayouts:
    def __init__(
        self,
        *,
        load_displays: LoadDisplays,
        apply_displays: ApplyDisplays,
        remembered: RememberedLayouts,
    ) -> None:
        self._load_displays = load_displays
        self._apply_displays = apply_displays
        self._remembered = remembered

    def initialize(self, displays: list[Display]) -> StartupAction:
        current = Layout.from_connected_displays(tuple(displays))
        if not current.displays:
            return StartupAction.NO_DISPLAYS
        saved = self._recent_for(current)
        if saved is None:
            self._remember(current)
            return StartupAction.SAVED
        self._apply(current.restore(saved))
        return StartupAction.RESTORED

    def reconcile(self, added_connector: str | None = None) -> None:
        self._apply(self._connected_layout(self.connected(), added_connector))

    def reposition(self, connector: str, position: Position) -> None:
        layout = self._connected_layout(self.connected()).reposition(connector, position)
        self._apply(layout)
        self._remember(layout)

    def state(self) -> Layout:
        current = self.connected()
        saved = self._recent_for(current)
        return current if saved is None else current.remember_disabled_settings(saved)

    def apply(self, changes: tuple[DisplayChange, ...]) -> None:
        layout = self.connected().with_changes(changes)
        self._apply(layout)
        self._remember(layout)

    def connected(self) -> Layout:
        return Layout.from_connected_displays(tuple(self._load_displays()))

    def _connected_layout(self, current: Layout, added_connector: str | None = None) -> Layout:
        saved = self._recent_for(current)
        if saved is not None:
            return current.restore(saved)
        return current if added_connector is None else current.place_new_display(added_connector)

    def _apply(self, layout: Layout) -> None:
        layout.require_enabled_display()
        self._apply_displays(layout.displays)

    def _recent_for(self, current: Layout) -> Layout | None:
        return next(
            (layout for layout in self._remembered.read() if current.matches_displays(layout)),
            None,
        )

    def _remember(self, layout: Layout) -> None:
        recent = [item for item in self._remembered.read() if not layout.matches_displays(item)]
        self._remembered.write([*recent, layout])
