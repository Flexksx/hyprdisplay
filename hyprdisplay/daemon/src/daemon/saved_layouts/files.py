from pathlib import Path

from pydantic import TypeAdapter

from core.saved_layouts import NamedLayout
from daemon.json_files import write_atomically

NAMED_LAYOUTS = TypeAdapter(list[NamedLayout])


class NamedLayoutFile:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[NamedLayout]:
        if not self._path.exists():
            return []
        return NAMED_LAYOUTS.validate_json(self._path.read_bytes())

    def write(self, layouts: list[NamedLayout]) -> None:
        write_atomically(self._path, NAMED_LAYOUTS.dump_json(layouts, indent=2))
