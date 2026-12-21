import json
from pathlib import Path

from pydantic import TypeAdapter

from core.layout import Layout
from core.saved_layouts import NamedLayout
from daemon.json_files import write_atomically

NAMED_LAYOUTS = TypeAdapter(list[NamedLayout])
LEGACY_NAMED_LAYOUTS = TypeAdapter(dict[str, Layout])


class NamedLayoutFile:
    def __init__(self, path: Path) -> None:
        self._path = path

    def read(self) -> list[NamedLayout]:
        if not self._path.exists():
            return []
        data = json.loads(self._path.read_bytes())
        if isinstance(data, dict):
            return [
                NamedLayout(name, layout)
                for name, layout in LEGACY_NAMED_LAYOUTS.validate_python(data).items()
            ]
        return NAMED_LAYOUTS.validate_python(data)

    def write(self, layouts: list[NamedLayout]) -> None:
        write_atomically(self._path, NAMED_LAYOUTS.dump_json(layouts, indent=2))
