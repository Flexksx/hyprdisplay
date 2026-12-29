from dataclasses import dataclass
from pathlib import Path

from pydantic import TypeAdapter

from core_model.display import DisplayKey
from core_model.layout import CustomLayoutKey, DefaultLayoutKey, Layout, LayoutKey
from daemon.display_payload import DisplaySettingsPayload, decode_settings, encode_settings


@dataclass(frozen=True, slots=True)
class _DisplayRecord:
    key: DisplayKey
    settings: DisplaySettingsPayload
    enabled: bool


@dataclass(frozen=True, slots=True)
class _LayoutRecord:
    displays: tuple[_DisplayRecord, ...]

    def to_layout[Key: LayoutKey](self, key: Key) -> Layout[Key]:
        return Layout(
            key,
            (
                (record.key, decode_settings(record.settings, enabled=record.enabled))
                for record in self.displays
            ),
        )

    @classmethod
    def from_layout[Key: LayoutKey](cls, layout: Layout[Key]) -> _LayoutRecord:
        return cls(
            tuple(
                _DisplayRecord(key, encode_settings(settings), settings.enabled)
                for key, settings in layout.settings_by_display.items()
            )
        )


LAYOUTS = TypeAdapter(list[_LayoutRecord])


@dataclass(frozen=True, slots=True)
class _NamedLayoutRecord:
    name: str
    layout: _LayoutRecord


NAMED_LAYOUTS = TypeAdapter(list[_NamedLayoutRecord])


def read_default_layouts(path: Path) -> list[Layout[DefaultLayoutKey]]:
    if not path.exists():
        return []
    records = LAYOUTS.validate_json(path.read_bytes())
    return [record.to_layout(DefaultLayoutKey.KEY) for record in records]


def write_default_layouts(path: Path, layouts: list[Layout[DefaultLayoutKey]]) -> None:
    records = [_LayoutRecord.from_layout(layout) for layout in layouts]
    _write_atomically(path, LAYOUTS.dump_json(records, indent=2))


def read_named_layouts(path: Path) -> list[Layout[CustomLayoutKey]]:
    if not path.exists():
        return []
    records = NAMED_LAYOUTS.validate_json(path.read_bytes())
    return [record.layout.to_layout(CustomLayoutKey(record.name)) for record in records]


def write_named_layouts(path: Path, layouts: list[Layout[CustomLayoutKey]]) -> None:
    records = [
        _NamedLayoutRecord(layout.key.name, _LayoutRecord.from_layout(layout)) for layout in layouts
    ]
    _write_atomically(path, NAMED_LAYOUTS.dump_json(records, indent=2))


def _write_atomically(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(payload)
    temporary.replace(path)
