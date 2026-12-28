from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from core_model.layout import CustomLayoutKey, DefaultLayoutKey, Layout
from daemon.json_files import write_atomically
from daemon.layout.format import LayoutRecord

LAYOUTS = TypeAdapter(list[LayoutRecord])


@dataclass(frozen=True, slots=True)
class _NamedLayoutRecord:
    name: str
    layout: LayoutRecord


NAMED_LAYOUTS = TypeAdapter(list[_NamedLayoutRecord])


class RememberedLayoutFile:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[Layout[DefaultLayoutKey]]:
        if not self._path.exists():
            return []
        records = LAYOUTS.validate_json(self._path.read_bytes())
        return [record.to_layout(DefaultLayoutKey.KEY) for record in records]

    def write(self, layouts: list[Layout[DefaultLayoutKey]]) -> None:
        records = [LayoutRecord.from_layout(layout) for layout in layouts]
        write_atomically(self._path, LAYOUTS.dump_json(records, indent=2))


class NamedLayoutFile:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[Layout[CustomLayoutKey]]:
        if not self._path.exists():
            return []
        records = NAMED_LAYOUTS.validate_json(self._path.read_bytes())
        return [record.layout.to_layout(CustomLayoutKey(record.name)) for record in records]

    def write(self, layouts: list[Layout[CustomLayoutKey]]) -> None:
        records = [
            _NamedLayoutRecord(layout.key.name, LayoutRecord.from_layout(layout))
            for layout in layouts
        ]
        write_atomically(self._path, NAMED_LAYOUTS.dump_json(records, indent=2))
