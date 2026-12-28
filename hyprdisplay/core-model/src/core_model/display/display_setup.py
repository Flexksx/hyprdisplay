from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from core_model.display.display import (
    Display,
    DisplayKey,
    DisplaySet,
    UnsupportedDisplayMode,
)
from core_model.display.display_settings import DisplaySettings


@dataclass(frozen=True, slots=True)
class DisplayNotFound:
    key: DisplayKey


type DisplayLookup = Display | DisplayNotFound


@dataclass(frozen=True, slots=True, init=False)
class DisplaySetup:
    _by_key: Mapping[DisplayKey, Display]

    def __init__(self, displays: Iterable[Display]) -> None:
        by_key: dict[DisplayKey, Display] = {}
        for display in displays:
            existing = by_key.get(display.key)
            if existing is not None:
                raise ValueError(
                    f"Duplicate display key for {existing.connector} and "
                    f"{display.connector}: {display.key}"
                )
            by_key[display.key] = display
        object.__setattr__(self, "_by_key", MappingProxyType(by_key))

    @property
    def displays(self) -> tuple[Display, ...]:
        return tuple(self._by_key.values())

    @property
    def display_set(self) -> DisplaySet:
        return DisplaySet(self._by_key)

    def find_connector(self, connector: str) -> Display | None:
        return next(
            (display for display in self._by_key.values() if display.connector == connector), None
        )

    def with_settings(
        self, settings: Mapping[DisplayKey, DisplaySettings]
    ) -> DisplaySetup | DisplayNotFound | UnsupportedDisplayMode:
        updated: dict[DisplayKey, Display] = {}
        for key, display_settings in settings.items():
            display = self[key]
            if not isinstance(display, Display):
                return display
            configured = display.configure(display_settings)
            if isinstance(configured, UnsupportedDisplayMode):
                return configured
            updated[key] = configured
        return DisplaySetup(updated.get(display.key, display) for display in self.displays)

    def __getitem__(self, key: DisplayKey) -> DisplayLookup:
        display = self._by_key.get(key)
        return DisplayNotFound(key) if display is None else display
