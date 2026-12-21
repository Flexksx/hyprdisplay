from pathlib import Path

from pydantic import TypeAdapter

from core.layout import Layout
from daemon.json_files import write_atomically

LAYOUTS = TypeAdapter(list[Layout])


class RememberedLayoutFile:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[Layout]:
        if not self._path.exists():
            return []
        return LAYOUTS.validate_json(self._path.read_bytes())

    def write(self, layouts: list[Layout]) -> None:
        write_atomically(self._path, LAYOUTS.dump_json(layouts, indent=2))
