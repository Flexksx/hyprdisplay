import json
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

from core_model.display import (
    Display,
    DisplayKey,
    DisplayModes,
    DisplayScale,
    DisplaySettings,
    NoDisplayModes,
    Position,
    Rotation,
)
from core_model.layout import CustomLayoutKey
from protocol.payload import (
    DisplayModePayload,
    DisplaySettingsPayload,
    decode_mode,
    decode_settings,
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

    @classmethod
    def from_settings(cls, key: DisplayKey, settings: DisplaySettings) -> MonitorPlacementPayload:
        return cls(
            key=key,
            x=settings.position.x,
            y=settings.position.y,
            mode=encode_mode(settings.mode),
            enabled=settings.enabled,
            scale=settings.scale,
            rotation=settings.rotation,
        )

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


class LayoutNameRequest(RequestMessage):
    name: str

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return CustomLayoutKey(value).name


class OptionalLayoutNameRequest(RequestMessage):
    name: str | None

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str | None) -> str | None:
        return None if value is None else CustomLayoutKey(value).name


class StateRequest(RequestMessage):
    action: Literal[Action.STATE]


class ApplyRequest(RequestMessage):
    action: Literal[Action.APPLY]
    displays: list[MonitorPlacementPayload]


class ApplyNamedRequest(LayoutNameRequest):
    action: Literal[Action.APPLY_NAMED]
    displays: list[MonitorPlacementPayload]


class SaveRequest(LayoutNameRequest):
    action: Literal[Action.SAVE]
    displays: list[MonitorPlacementPayload]


class LoadRequest(LayoutNameRequest):
    action: Literal[Action.LOAD]
    keys: list[DisplayKey] | None = None


class ActivateRequest(OptionalLayoutNameRequest):
    action: Literal[Action.ACTIVATE]
    keys: list[DisplayKey]


class DeleteRequest(LayoutNameRequest):
    action: Literal[Action.DELETE]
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


def encode_request(request: Request) -> bytes:
    return request.model_dump_json().encode() + b"\n"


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


def decode_display(state: DisplayState) -> Display:
    decoded_modes = tuple(decode_mode(mode) for mode in state.available_modes)
    available = (
        NoDisplayModes()
        if not decoded_modes
        else DisplayModes((decoded_modes[0], *decoded_modes[1:]))
    )
    return Display(
        key=state.key,
        settings=decode_settings(state.settings, enabled=state.enabled),
        available_modes=available,
        connector=state.connector,
    )


class DisplayPreview(BaseModel):
    key: DisplayKey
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
            key=display.key,
            connector=display.connector,
            x=settings.position.x,
            y=settings.position.y,
            mode=encode_mode(settings.mode),
            enabled=settings.enabled,
            scale=settings.scale,
            rotation=settings.rotation,
        )


def decode_preview(preview: DisplayPreview) -> tuple[DisplayKey, DisplaySettings]:
    settings = DisplaySettings(
        mode=decode_mode(preview.mode),
        position=Position(preview.x, preview.y),
        scale=preview.scale,
        rotation=preview.rotation,
        enabled=preview.enabled,
    )
    return preview.key, settings


class LayoutState(BaseModel):
    displays: list[DisplayState]
    layouts: tuple[str, ...]
    active_layout: str | None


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
    ACTIVE_LAYOUT_CHANGED = "active_layout_changed"
    UNSUPPORTED_MODE = "unsupported_mode"
    LAYOUT_NOT_FOUND = "layout_not_found"
    ACTIVE_LAYOUT_DELETION = "active_layout_deletion"
    NO_CONNECTED_DISPLAYS = "no_connected_displays"
    REJECTED = "rejected"
    OPERATION_FAILED = "operation_failed"


class Failure(BaseModel):
    code: FailureCode
    error: str


type Response = Acknowledgement | StateReply | PreviewReply | LayoutNamesReply | Failure


def parse_reply[T: BaseModel](data: bytes, reply_type: type[T]) -> T | Failure:
    raw: object = json.loads(data)
    if not isinstance(raw, dict):
        raise ValueError("Response must be a JSON object")
    if "error" in raw:
        return Failure.model_validate(raw)
    return reply_type.model_validate(raw)
