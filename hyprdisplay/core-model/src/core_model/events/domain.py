from dataclasses import dataclass

from core_model.display import DisplayKey


@dataclass(frozen=True, slots=True)
class DisplayConnected:
    key: DisplayKey
