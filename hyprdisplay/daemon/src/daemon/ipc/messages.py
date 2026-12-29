from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from core_model.display import (
    Display,
    DisplayKey,
    DisplayScale,
    DisplaySettings,
    NoDisplayModes,
    Position,
    Rotation,
)
from daemon.display_payload import (
    DisplayModePayload,
    DisplaySettingsPayload,
    decode_mode,
    encode_mode,
    encode_settings,
)


class MonitorPlacementPayload(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    x: int
    y: int
    key: DisplayKey
    mode: DisplayModePayload
    enabled: bool
    scale: DisplayScale
    rotation: Rotation

    def to_layout_entry(self) -> tuple[DisplayKey, DisplaySettings]:
        return (
            self.key,
            DisplaySettings(
                mode=decode_mode(self.mode),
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


class RequestMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StateRequest(RequestMessage):
    action: Literal[Action.STATE]


class ApplyRequest(RequestMessage):
    action: Literal[Action.APPLY]
    displays: list[MonitorPlacementPayload]


class ApplyNamedRequest(RequestMessage):
    action: Literal[Action.APPLY_NAMED]
    name: str
    displays: list[MonitorPlacementPayload]


class SaveRequest(RequestMessage):
    action: Literal[Action.SAVE]
    name: str
    displays: list[MonitorPlacementPayload]


class LoadRequest(RequestMessage):
    action: Literal[Action.LOAD]
    name: str
    keys: list[DisplayKey] | None = None


class ActivateRequest(RequestMessage):
    action: Literal[Action.ACTIVATE]
    name: str | None
    keys: list[DisplayKey]


class DeleteRequest(RequestMessage):
    action: Literal[Action.DELETE]
    name: str
    keys: list[DisplayKey] | None = None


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


class DisplayState(BaseModel):
    key: DisplayKey
    settings: DisplaySettingsPayload
    available_modes: tuple[DisplayModePayload, ...]
    connector: str
    enabled: bool

    @classmethod
    def from_display(cls, display: Display) -> DisplayState:
        modes = display.available_modes
        return cls(
            key=display.key,
            settings=encode_settings(display.settings),
            available_modes=()
            if isinstance(modes, NoDisplayModes)
            else tuple(map(encode_mode, sorted(modes.modes, reverse=True))),
            connector=display.connector,
            enabled=display.settings.enabled,
        )


class DisplayPreview(BaseModel):
    connector: str
    x: int
    y: int
    mode: DisplayModePayload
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
            mode=encode_mode(settings.mode),
            enabled=settings.enabled,
            scale=settings.scale,
            rotation=settings.rotation,
        )


class LayoutState(BaseModel):
    displays: list[DisplayState]
    layouts: tuple[str, ...]
    active_profile: str | None


class Acknowledgement(BaseModel):
    result: None = None


class StateReply(BaseModel):
    result: LayoutState


class PreviewReply(BaseModel):
    result: list[DisplayPreview]


class LayoutNamesReply(BaseModel):
    result: tuple[str, ...]


class FailureCode(StrEnum):
    INVALID_REQUEST = "invalid_request"
    CONNECTED_DISPLAYS_CHANGED = "connected_displays_changed"
    ACTIVE_PROFILE_CHANGED = "active_profile_changed"
    UNSUPPORTED_MODE = "unsupported_mode"
    LAYOUT_NOT_FOUND = "layout_not_found"
    ACTIVE_PROFILE_DELETION = "active_profile_deletion"
    REJECTED = "rejected"
    OPERATION_FAILED = "operation_failed"


class Failure(BaseModel):
    code: FailureCode = Field(exclude=True)
    error: str


type Response = Acknowledgement | StateReply | PreviewReply | LayoutNamesReply | Failure
