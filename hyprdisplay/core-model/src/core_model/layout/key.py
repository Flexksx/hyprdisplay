from dataclasses import dataclass
from typing import ClassVar


@dataclass(frozen=True, slots=True)
class DefaultLayoutKey:
    KEY: ClassVar[DefaultLayoutKey]
    name: ClassVar[str] = "default"


DefaultLayoutKey.KEY = DefaultLayoutKey()


@dataclass(frozen=True, slots=True)
class CustomLayoutKey:
    name: str

    def __post_init__(self) -> None:
        name = self.name.strip()
        if not name:
            raise ValueError("Layout name must not be empty")
        object.__setattr__(self, "name", name)


type LayoutKey = DefaultLayoutKey | CustomLayoutKey
