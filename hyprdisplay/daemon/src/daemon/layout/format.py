from dataclasses import dataclass

from core_model.display import (
    DisplayKey,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
    Position,
    Rotation,
)
from core_model.layout import Layout, LayoutKey


@dataclass(frozen=True, slots=True)
class _SettingsRecord:
    mode: DisplayMode
    position: Position
    scale: DisplayScale
    rotation: Rotation


@dataclass(frozen=True, slots=True)
class _DisplayRecord:
    key: DisplayKey
    settings: _SettingsRecord
    enabled: bool

    def to_settings(self) -> DisplaySettings:
        return DisplaySettings(
            self.settings.mode,
            self.settings.position,
            self.settings.scale,
            self.settings.rotation,
            enabled=self.enabled,
        )

    @classmethod
    def from_settings(cls, key: DisplayKey, settings: DisplaySettings) -> _DisplayRecord:
        return cls(
            key,
            _SettingsRecord(settings.mode, settings.position, settings.scale, settings.rotation),
            settings.enabled,
        )


@dataclass(frozen=True, slots=True)
class LayoutRecord:
    displays: tuple[_DisplayRecord, ...]

    def to_layout[Key: LayoutKey](self, key: Key) -> Layout[Key]:
        entries = ((record.key, record.to_settings()) for record in self.displays)
        return Layout(key, entries)

    @classmethod
    def from_layout[Key: LayoutKey](cls, layout: Layout[Key]) -> LayoutRecord:
        return cls(
            tuple(
                _DisplayRecord.from_settings(key, settings)
                for key, settings in layout.displays.items()
            )
        )
