import logging
import socket
import threading
from typing import assert_never

from core_model.display import UnsupportedDisplayMode
from core_model.layout import (
    ConnectedDisplaysChanged,
    DisplayAdded,
    DisplayRemoved,
)
from daemon.layouts import service as layouts
from daemon.layouts.service import ProfileSession
from daemon.settings import Settings


def listen(
    connection: socket.socket,
    lock: threading.RLock,
    settings: Settings,
    session: ProfileSession,
) -> None:
    with connection.makefile(encoding="utf-8") as stream:
        for event in stream:
            with lock:
                _handle_event(event, settings, session)


def _handle_event(event: str, settings: Settings, session: ProfileSession) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        logging.info("Monitor connected: %s", connector)
        change = DisplayAdded(connector)
    elif separator and name == "monitorremoved":
        logging.info("Monitor disconnected: %s", connector)
        change = DisplayRemoved()
    else:
        return

    outcome = layouts.handle_display_setup_change(
        change, session=session, hyprctl=settings.hyprctl, layout_path=settings.layout_path
    )
    match outcome:
        case None:
            return
        case ConnectedDisplaysChanged():
            logging.warning("Connected displays changed before the layout could be restored")
        case UnsupportedDisplayMode(connector):
            logging.warning("Cannot restore the layout: invalid mode for %s", connector)
        case _:
            assert_never(outcome)
