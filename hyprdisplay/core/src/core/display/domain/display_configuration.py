from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from core.display.domain.display import Display, DisplayKey


@dataclass(frozen=True, slots=True)
class DisplayNotFound:
    key: DisplayKey


@dataclass(frozen=True, slots=True)
class AmbiguousDisplayKey:
    key: DisplayKey


type DisplayLookupFailure = DisplayNotFound | AmbiguousDisplayKey
type DisplayLookup = Display | DisplayLookupFailure


@dataclass(frozen=True, slots=True, init=False)
class DisplayConfiguration:
    _by_key: Mapping[DisplayKey, tuple[Display, ...]]

    def __init__(self, displays: Iterable[Display]) -> None:
        by_key: dict[DisplayKey, list[Display]] = {}
        for display in displays:
            by_key.setdefault(display.key, []).append(display)
        object.__setattr__(
            self, "_by_key", MappingProxyType({key: tuple(items) for key, items in by_key.items()})
        )

    @property
    def displays(self) -> tuple[Display, ...]:
        return tuple(display for matches in self._by_key.values() for display in matches)

    @property
    def display_keys(self) -> frozenset[DisplayKey]:
        return frozenset(self._by_key)

    def __getitem__(self, key: DisplayKey) -> DisplayLookup:
        matches = self._by_key.get(key, ())
        if not matches:
            return DisplayNotFound(key)
        if len(matches) > 1:
            return AmbiguousDisplayKey(key)
        return matches[0]
