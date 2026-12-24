from dataclasses import dataclass, replace

from core.display.domain.display_settings import DisplayMode, DisplaySettings


@dataclass(frozen=True, slots=True)
class DisplayKey:
    make: str
    model: str
    serial: str

    def __post_init__(self) -> None:
        if not (self.make.strip() or self.model.strip() or self.serial.strip()):
            raise ValueError("Display key must not be empty")


@dataclass(frozen=True, slots=True)
class UnsupportedDisplayMode:
    connector: str


@dataclass(frozen=True, slots=True)
class Display:
    key: DisplayKey
    settings: DisplaySettings
    available_modes: tuple[DisplayMode, ...] = ()
    connector: str = ""
    enabled: bool = True

    @property
    def preferred_mode(self) -> DisplayMode:
        if not self.available_modes:
            raise ValueError("Display has no available modes")
        return max(self.available_modes, key=lambda mode: (mode.resolution, mode.refresh_rate))

    def apply_settings(self, settings: DisplaySettings) -> Display:
        return replace(self, settings=settings)

    def supports_mode(self, mode: DisplayMode) -> bool:
        return mode in self.available_modes

    def configure(
        self, settings: DisplaySettings, *, enabled: bool
    ) -> Display | UnsupportedDisplayMode:
        if not self.supports_mode(settings.mode):
            return UnsupportedDisplayMode(self.connector)
        return replace(self, settings=settings, enabled=enabled)

    def disable(self) -> Display:
        return replace(self, enabled=False)

    def enable(self) -> Display:
        return replace(self, enabled=True)
