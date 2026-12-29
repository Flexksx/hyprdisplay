from dataclasses import dataclass
from typing import Protocol, assert_never

from pydantic import BaseModel

from core_model.layout import CustomLayoutKey
from gui.layout_editor import (
    DefaultTarget,
    Editing,
    LayoutModel,
    NamedTarget,
    NoDisplays,
    NotLoaded,
    load_state,
    with_layouts,
)
from protocol import (
    Acknowledgement,
    Action,
    ActivateRequest,
    ApplyNamedRequest,
    ApplyRequest,
    DeleteRequest,
    Failure,
    FailureCode,
    LayoutNamesReply,
    MonitorPlacementPayload,
    Request,
    SaveRequest,
    StateReply,
    StateRequest,
    decode_display,
)


class RequestError(Exception):
    pass


class RequestSender(Protocol):
    def __call__[Reply: BaseModel](
        self, message: Request, *, reply_type: type[Reply]
    ) -> Reply | Failure: ...


@dataclass(frozen=True, slots=True)
class Accepted[T]:
    value: T


@dataclass(frozen=True, slots=True)
class ConnectedDisplaysChanged:
    message: str


@dataclass(frozen=True, slots=True)
class ActiveLayoutChanged:
    message: str


@dataclass(frozen=True, slots=True)
class UnsupportedDisplayMode:
    message: str


@dataclass(frozen=True, slots=True)
class NamedLayoutNotFound:
    message: str


@dataclass(frozen=True, slots=True)
class ActiveLayoutDeletion:
    message: str


@dataclass(frozen=True, slots=True)
class NoConnectedDisplays:
    message: str


type RequestFailure = (
    ConnectedDisplaysChanged
    | ActiveLayoutChanged
    | UnsupportedDisplayMode
    | NamedLayoutNotFound
    | ActiveLayoutDeletion
    | NoConnectedDisplays
)
type ApplyOutcome = (
    Accepted[None] | ConnectedDisplaysChanged | ActiveLayoutChanged | UnsupportedDisplayMode
)
type ActivateOutcome = (
    Accepted[None]
    | ConnectedDisplaysChanged
    | NoConnectedDisplays
    | NamedLayoutNotFound
    | UnsupportedDisplayMode
)
type SaveOutcome = (
    Accepted[tuple[CustomLayoutKey, ...]]
    | ConnectedDisplaysChanged
    | NoConnectedDisplays
    | UnsupportedDisplayMode
)
type DeleteOutcome = (
    Accepted[tuple[CustomLayoutKey, ...]]
    | ConnectedDisplaysChanged
    | NamedLayoutNotFound
    | ActiveLayoutDeletion
)


class LayoutSettingsController:
    def __init__(self, model: LayoutModel, request: RequestSender) -> None:
        self.model = model
        self.request = request

    def refresh(self) -> NoDisplays | Editing:
        reply = self.request(StateRequest(action=Action.STATE), reply_type=StateReply)
        if isinstance(reply, Failure):
            raise RequestError(reply.error)
        displays = tuple(decode_display(display) for display in reply.result.displays)
        layouts = _decoded_names(reply.result.layouts)
        active = (
            None
            if reply.result.active_layout is None
            else CustomLayoutKey(reply.result.active_layout)
        )
        state = load_state(displays, layouts, active)
        self.model.state = state
        return state

    def apply(self) -> ApplyOutcome:
        editing = self._editing()
        displays = _placements(editing)
        match editing.target:
            case DefaultTarget():
                reply = self.request(
                    ApplyRequest(action=Action.APPLY, displays=displays),
                    reply_type=Acknowledgement,
                )
            case NamedTarget(key=key):
                reply = self.request(
                    ApplyNamedRequest(action=Action.APPLY_NAMED, name=key.name, displays=displays),
                    reply_type=Acknowledgement,
                )
        if not isinstance(reply, Failure):
            return Accepted(None)
        failure = _failure_outcome(reply)
        match failure:
            case ConnectedDisplaysChanged() | ActiveLayoutChanged() | UnsupportedDisplayMode():
                return failure
            case NamedLayoutNotFound() | ActiveLayoutDeletion() | NoConnectedDisplays():
                raise RequestError(failure.message)
        assert_never(failure)

    def activate(self, key: CustomLayoutKey | None) -> ActivateOutcome:
        editing = self._editing()
        reply = self.request(
            ActivateRequest(
                action=Action.ACTIVATE,
                name=None if key is None else key.name,
                keys=list(editing.display_keys),
            ),
            reply_type=Acknowledgement,
        )
        if not isinstance(reply, Failure):
            return Accepted(None)
        failure = _failure_outcome(reply)
        match failure:
            case (
                ConnectedDisplaysChanged()
                | NoConnectedDisplays()
                | NamedLayoutNotFound()
                | UnsupportedDisplayMode()
            ):
                return failure
            case ActiveLayoutChanged() | ActiveLayoutDeletion():
                raise RequestError(failure.message)
        assert_never(failure)

    def save(self, key: CustomLayoutKey) -> SaveOutcome:
        editing = self._editing()
        reply = self.request(
            SaveRequest(action=Action.SAVE, name=key.name, displays=_placements(editing)),
            reply_type=LayoutNamesReply,
        )
        if not isinstance(reply, Failure):
            names = _decoded_names(reply.result)
            self.model.state = with_layouts(self.model.state, names)
            return Accepted(names)
        failure = _failure_outcome(reply)
        match failure:
            case ConnectedDisplaysChanged() | NoConnectedDisplays() | UnsupportedDisplayMode():
                return failure
            case ActiveLayoutChanged() | NamedLayoutNotFound() | ActiveLayoutDeletion():
                raise RequestError(failure.message)
        assert_never(failure)

    def delete(self, key: CustomLayoutKey) -> DeleteOutcome:
        editing = self._editing()
        reply = self.request(
            DeleteRequest(
                action=Action.DELETE,
                name=key.name,
                keys=list(editing.display_keys),
            ),
            reply_type=LayoutNamesReply,
        )
        if not isinstance(reply, Failure):
            names = _decoded_names(reply.result)
            self.model.state = with_layouts(self.model.state, names)
            return Accepted(names)
        failure = _failure_outcome(reply)
        match failure:
            case ConnectedDisplaysChanged() | NamedLayoutNotFound() | ActiveLayoutDeletion():
                return failure
            case ActiveLayoutChanged() | UnsupportedDisplayMode() | NoConnectedDisplays():
                raise RequestError(failure.message)
        assert_never(failure)

    def _editing(self) -> Editing:
        state = self.model.state
        match state:
            case Editing():
                return state
            case NoDisplays() | NotLoaded():
                raise RequestError("Displays are not loaded")
        assert_never(state)


def _placements(editing: Editing) -> list[MonitorPlacementPayload]:
    return [
        MonitorPlacementPayload.from_settings(draft.key, draft.change.to_settings())
        for draft in editing.drafts.items
    ]


def _decoded_names(names: tuple[str, ...]) -> tuple[CustomLayoutKey, ...]:
    try:
        return tuple(CustomLayoutKey(name) for name in names)
    except ValueError as error:
        raise RequestError(str(error)) from error


def _failure_outcome(failure: Failure) -> RequestFailure:
    match failure.code:
        case FailureCode.CONNECTED_DISPLAYS_CHANGED:
            return ConnectedDisplaysChanged(failure.error)
        case FailureCode.ACTIVE_LAYOUT_CHANGED:
            return ActiveLayoutChanged(failure.error)
        case FailureCode.UNSUPPORTED_MODE:
            return UnsupportedDisplayMode(failure.error)
        case FailureCode.LAYOUT_NOT_FOUND:
            return NamedLayoutNotFound(failure.error)
        case FailureCode.ACTIVE_LAYOUT_DELETION:
            return ActiveLayoutDeletion(failure.error)
        case FailureCode.NO_CONNECTED_DISPLAYS:
            return NoConnectedDisplays(failure.error)
        case FailureCode.INVALID_REQUEST | FailureCode.REJECTED | FailureCode.OPERATION_FAILED:
            raise RequestError(failure.error)
    assert_never(failure.code)
