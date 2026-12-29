import logging
from pathlib import Path
from typing import assert_never

from core_model.display import DisplaySet, UnsupportedDisplayMode
from core_model.layout import (
    ConnectedDisplaysChanged,
    CustomLayoutKey,
    DefaultLayoutKey,
    Layout,
    NoConnectedDisplays,
)
from daemon.layouts import service as layouts
from daemon.layouts.service import (
    ActiveLayoutChanged,
    ApplyLayoutOutcome,
    CannotDeleteActiveLayout,
    LayoutActivated,
    LayoutApplied,
    LayoutSession,
    NamedLayoutNotFound,
)
from protocol import (
    Acknowledgement,
    ActivateRequest,
    ApplyNamedRequest,
    ApplyRequest,
    DeleteRequest,
    DisplayPreview,
    DisplayState,
    Failure,
    FailureCode,
    LayoutNamesReply,
    LayoutState,
    LoadRequest,
    PreviewReply,
    Request,
    Response,
    SaveRequest,
    StateReply,
    StateRequest,
)

LOGGER = logging.getLogger(__name__)


def dispatch(
    request: Request, *, session: LayoutSession, hyprctl: str, layout_path: Path
) -> Response:
    match request:
        case StateRequest():
            displays, names, active = layouts.state(
                session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            state: LayoutState = LayoutState(
                displays=[DisplayState.from_display(d) for d in displays],
                layouts=names,
                active_layout=active.name if active is not None else None,
            )
            return StateReply(result=state)
        case LoadRequest(name=name, keys=keys):
            loaded: layouts.LoadNamedOutcome = layouts.load_named(
                CustomLayoutKey(name),
                expected_displays=None if keys is None else DisplaySet(frozenset(keys)),
                hyprctl=hyprctl,
                layout_path=layout_path,
            )
            if isinstance(loaded, tuple):
                return PreviewReply(
                    result=[DisplayPreview.from_display(display) for display in loaded]
                )
            return _layout_rejection(loaded)
        case ActivateRequest(name=name, keys=keys):
            key = DefaultLayoutKey.KEY if name is None else CustomLayoutKey(name)
            activated = layouts.activate(
                key,
                display_set=DisplaySet(frozenset(keys)),
                session=session,
                hyprctl=hyprctl,
                layout_path=layout_path,
            )
            if isinstance(activated, LayoutActivated):
                return Acknowledgement()
            return _layout_rejection(activated)
        case DeleteRequest(name=name, keys=keys):
            deleted: layouts.DeleteNamedOutcome = layouts.delete_named(
                CustomLayoutKey(name),
                expected_displays=None if keys is None else DisplaySet(frozenset(keys)),
                session=session,
                hyprctl=hyprctl,
                layout_path=layout_path,
            )
            if isinstance(deleted, tuple):
                LOGGER.info("Deleted layout: %s", name)
                return LayoutNamesReply(result=deleted)
            return _layout_rejection(deleted)
        case ApplyRequest(displays=displays):
            LOGGER.info("Requested edits to Default for %s monitors", len(displays))
            layout = Layout(
                DefaultLayoutKey.KEY, (display.to_layout_entry() for display in displays)
            )
            outcome = layouts.apply(
                layout, session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            return _apply_response(outcome, "Default")
        case ApplyNamedRequest(name=name, displays=displays):
            named = CustomLayoutKey(name)
            LOGGER.info(
                "Requested edits to named layout %r for %s monitors", named.name, len(displays)
            )
            named_layout = Layout(named, (display.to_layout_entry() for display in displays))
            outcome = layouts.apply_named(
                named_layout, session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            return _apply_response(outcome, named.name)
        case SaveRequest(name=name, displays=displays):
            named = CustomLayoutKey(name)
            layout = Layout(named, (display.to_layout_entry() for display in displays))
            saved = layouts.save_named(layout, hyprctl=hyprctl, layout_path=layout_path)
            if isinstance(saved, tuple):
                LOGGER.info("Saved layout: %s", named.name)
                return LayoutNamesReply(result=saved)
            return _layout_rejection(saved)
    assert_never(request)


def _apply_response(outcome: ApplyLayoutOutcome, name: str) -> Acknowledgement | Failure:
    if isinstance(outcome, LayoutApplied):
        LOGGER.info("Saved %r after Hyprland acknowledged the monitor rules", name)
        return Acknowledgement()
    failure: Failure = _layout_rejection(outcome)
    LOGGER.warning("Did not apply %r: %s", name, failure.error)
    return failure


def _layout_rejection(
    outcome: ConnectedDisplaysChanged
    | UnsupportedDisplayMode
    | ActiveLayoutChanged
    | NamedLayoutNotFound
    | CannotDeleteActiveLayout
    | NoConnectedDisplays,
) -> Failure:
    match outcome:
        case ConnectedDisplaysChanged():
            return Failure(
                code=FailureCode.CONNECTED_DISPLAYS_CHANGED,
                error="Connected displays have changed; refresh and try again",
            )
        case UnsupportedDisplayMode(connector):
            return Failure(code=FailureCode.UNSUPPORTED_MODE, error=f"Invalid mode for {connector}")
        case ActiveLayoutChanged():
            return Failure(
                code=FailureCode.ACTIVE_LAYOUT_CHANGED,
                error="The active layout has changed; refresh and try again",
            )
        case NamedLayoutNotFound():
            return Failure(
                code=FailureCode.LAYOUT_NOT_FOUND, error="Unknown layout for connected displays"
            )
        case CannotDeleteActiveLayout():
            return Failure(
                code=FailureCode.ACTIVE_LAYOUT_DELETION,
                error="Switch away from the active layout before deleting it",
            )
        case NoConnectedDisplays():
            return Failure(code=FailureCode.NO_CONNECTED_DISPLAYS, error="No monitors connected")
    assert_never(outcome)
