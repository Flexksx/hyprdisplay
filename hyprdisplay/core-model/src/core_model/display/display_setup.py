from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import override

from core_model.display.display import Display, DisplayKey, DisplaySet


@dataclass(frozen=True, slots=True)
class DisplayNotFound:
    key: DisplayKey


type DisplayLookup = Display | DisplayNotFound


@dataclass(frozen=True, slots=True, init=False, eq=False)
class DisplaySetup(Mapping[DisplayKey, Display]):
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

    @override
    def __getitem__(self, key: DisplayKey) -> Display:
        return self._by_key[key]

    @override
    def __iter__(self) -> Iterator[DisplayKey]:
        return iter(self._by_key)

    @override
    def __len__(self) -> int:
        return len(self._by_key)

    @property
    def display_set(self) -> DisplaySet:
        return DisplaySet(frozenset(self))


def find_display_by_connector(setup: DisplaySetup, connector: str) -> Display | None:
    return next((display for display in setup.values() if display.connector == connector), None)
