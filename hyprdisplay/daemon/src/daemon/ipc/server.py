import logging
from pathlib import Path
from typing import assert_never

from core_model.display import DisplaySet, UnsupportedDisplayMode
from core_model.layout import ConnectedDisplaysChanged, CustomLayoutKey, DefaultLayoutKey, Layout
from daemon.ipc.messages import (
    REQUEST,
    ActivateRequest,
    ApplyNamedRequest,
    ApplyRequest,
    DeleteRequest,
    DisplayPreview,
    DisplayState,
    Failure,
    LayoutState,
    LoadRequest,
    Response,
    SaveRequest,
    StateRequest,
    Success,
)
from daemon.layouts import service as layouts
from daemon.layouts.service import (
    ActiveProfileChanged,
    ApplyLayoutOutcome,
    LayoutApplied,
    ProfileSession,
)

LOGGER = logging.getLogger(__name__)


def dispatch(data: bytes, *, session: ProfileSession, hyprctl: str, layout_path: Path) -> Response:
    request = REQUEST.validate_json(data)
    match request:
        case StateRequest():
            displays, names, active = layouts.state(
                session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            state = LayoutState(
                displays=[DisplayState.from_display(d) for d in displays],
                layouts=names,
                active_profile=active.name if active is not None else None,
            )
            return Success(result=state)
        case LoadRequest(name=name):
            displays = layouts.load_named(
                CustomLayoutKey(name), hyprctl=hyprctl, layout_path=layout_path
            )
            return Success(result=[DisplayPreview.from_display(display) for display in displays])
        case ActivateRequest(name=name, keys=keys):
            key = DefaultLayoutKey.KEY if name is None else CustomLayoutKey(name)
            layouts.activate(
                key,
                display_set=DisplaySet(keys),
                session=session,
                hyprctl=hyprctl,
                layout_path=layout_path,
            )
            return Success()
        case DeleteRequest(name=name):
            names = layouts.delete_named(
                CustomLayoutKey(name), session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            logging.info("Deleted layout: %s", name)
            return Success(result=names)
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
            profile = Layout(named, (display.to_layout_entry() for display in displays))
            outcome = layouts.apply_named(
                profile, session=session, hyprctl=hyprctl, layout_path=layout_path
            )
            return _apply_response(outcome, named.name)
        case SaveRequest(name=name, displays=displays):
            named = CustomLayoutKey(name)
            layout = Layout(named, (display.to_layout_entry() for display in displays))
            layouts.save_named(layout, hyprctl=hyprctl, layout_path=layout_path)
            logging.info("Saved layout: %s", named.name)
            return Success()
    assert_never(request)


def _apply_response(outcome: ApplyLayoutOutcome, name: str) -> Response:
    match outcome:
        case LayoutApplied():
            LOGGER.info("Saved %r after Hyprland acknowledged the monitor rules", name)
            return Success()
        case ConnectedDisplaysChanged():
            error = "Connected displays have changed; refresh and try again"
        case UnsupportedDisplayMode(connector):
            error = f"Invalid mode for {connector}"
        case ActiveProfileChanged():
            error = "The active profile has changed; refresh and try again"
        case _:
            assert_never(outcome)
    LOGGER.warning("Did not apply %r: %s", name, error)
    return Failure(error=error)
