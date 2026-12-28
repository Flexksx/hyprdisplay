from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_serializer

from core_model.display import (
    Display,
    DisplayKey,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
    Position,
    Rotation,
)


class MonitorPlacementPayload(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    x: int
    y: int
    key: DisplayKey
    mode: DisplayMode
    enabled: bool
    scale: DisplayScale
    rotation: Rotation

    def to_layout_entry(self) -> tuple[DisplayKey, DisplaySettings]:
        return (
            self.key,
            DisplaySettings(
                mode=self.mode,
                position=Position(self.x, self.y),
                scale=self.scale,
                rotation=self.rotation,
                enabled=self.enabled,
            ),
        )


class Action(StrEnum):
    STATE = "state"
    APPLY = "apply"
    APPLY_NAMED = "apply_named"
    SAVE = "save"
    LOAD = "load"
    ACTIVATE = "activate"
    DELETE = "delete"


class StateRequest(BaseModel):
    action: Literal[Action.STATE]


class ApplyRequest(BaseModel):
    action: Literal[Action.APPLY]
    displays: list[MonitorPlacementPayload]


class ApplyNamedRequest(BaseModel):
    action: Literal[Action.APPLY_NAMED]
    name: str
    displays: list[MonitorPlacementPayload]


class SaveRequest(BaseModel):
    action: Literal[Action.SAVE]
    name: str
    displays: list[MonitorPlacementPayload]


class LoadRequest(BaseModel):
    action: Literal[Action.LOAD]
    name: str


class ActivateRequest(BaseModel):
    action: Literal[Action.ACTIVATE]
    name: str | None
    keys: list[DisplayKey]


class DeleteRequest(BaseModel):
    action: Literal[Action.DELETE]
    name: str


type Request = Annotated[
    StateRequest
    | ApplyRequest
    | ApplyNamedRequest
    | SaveRequest
    | LoadRequest
    | ActivateRequest
    | DeleteRequest,
    Field(discriminator="action"),
]
REQUEST = TypeAdapter(Request)
DISPLAY_SETTINGS = TypeAdapter(DisplaySettings)


class DisplayState(BaseModel):
    key: DisplayKey
    settings: DisplaySettings
    available_modes: tuple[DisplayMode, ...]
    connector: str
    enabled: bool

    @classmethod
    def from_display(cls, display: Display) -> DisplayState:
        return cls(
            key=display.key,
            settings=display.settings,
            available_modes=display.available_modes,
            connector=display.connector,
            enabled=display.settings.enabled,
        )

    @field_serializer("settings")
    def serialize_settings(self, settings: DisplaySettings) -> object:
        return DISPLAY_SETTINGS.dump_python(settings, mode="json", exclude={"enabled"})


class DisplayPreview(BaseModel):
    connector: str
    x: int
    y: int
    mode: DisplayMode
    enabled: bool
    scale: DisplayScale
    rotation: Rotation

    @classmethod
    def from_display(cls, display: Display) -> DisplayPreview:
        settings = display.settings
        return cls(
            connector=display.connector,
            x=settings.position.x,
            y=settings.position.y,
            mode=settings.mode,
            enabled=settings.enabled,
            scale=settings.scale,
            rotation=settings.rotation,
        )


class LayoutState(BaseModel):
    displays: list[DisplayState]
    layouts: tuple[str, ...]
    active_profile: str | None


class Success(BaseModel):
    result: LayoutState | list[DisplayPreview] | tuple[str, ...] | None = None


class Failure(BaseModel):
    error: str


type Response = Success | Failure
