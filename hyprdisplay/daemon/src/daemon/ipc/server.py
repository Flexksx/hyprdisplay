import logging
from pathlib import Path
from typing import assert_never

from core_model.display import DisplaySet, UnsupportedDisplayMode
from core_model.layout import ConnectedDisplaysChanged, CustomLayoutKey, DefaultLayoutKey, Layout
from daemon.ipc.messages import (
    REQUEST,
    ActivateRequest,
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
from daemon.layouts.service import LayoutApplied, ProfileSession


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
            layout = Layout(
                DefaultLayoutKey.KEY, (display.to_layout_entry() for display in displays)
            )
            return _apply_layout(layout, session=session, hyprctl=hyprctl, layout_path=layout_path)
        case SaveRequest(name=name, displays=displays):
            named = CustomLayoutKey(name)
            layout = Layout(named, (display.to_layout_entry() for display in displays))
            layouts.save_named(layout, hyprctl=hyprctl, layout_path=layout_path)
            logging.info("Saved layout: %s", named.name)
            return Success()
    assert_never(request)


def _apply_layout(
    layout: Layout[DefaultLayoutKey], *, session: ProfileSession, hyprctl: str, layout_path: Path
) -> Response:
    outcome = layouts.apply(layout, session=session, hyprctl=hyprctl, layout_path=layout_path)
    match outcome:
        case LayoutApplied():
            logging.info("Applied layout for %s monitors", len(layout.displays))
            return Success()
        case ConnectedDisplaysChanged():
            return Failure(error="Connected displays have changed; refresh and try again")
        case UnsupportedDisplayMode(connector):
            return Failure(error=f"Invalid mode for {connector}")
    assert_never(outcome)
