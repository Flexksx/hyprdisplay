import logging
import socket
import threading
from typing import Protocol, assert_never

from core_model.display import UnsupportedDisplayMode
from core_model.layout import (
    ConnectedDisplaysChanged,
    DisplayAdded,
    DisplayRemoved,
    DisplaySetupChange,
    SetupChangeRejection,
)


class HandleDisplaySetupChange(Protocol):
    def __call__(self, change: DisplaySetupChange, /) -> SetupChangeRejection | None: ...


def listen(
    connection: socket.socket,
    lock: threading.RLock,
    handle_display_setup_change: HandleDisplaySetupChange,
) -> None:
    with connection.makefile(encoding="utf-8") as stream:
        for event in stream:
            with lock:
                _handle_event(event, handle_display_setup_change)


def _handle_event(event: str, handle_display_setup_change: HandleDisplaySetupChange) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        logging.info("Monitor connected: %s", connector)
        outcome = handle_display_setup_change(DisplayAdded(connector))
    elif separator and name == "monitorremoved":
        logging.info("Monitor disconnected: %s", connector)
        outcome = handle_display_setup_change(DisplayRemoved())
    else:
        return

    match outcome:
        case None:
            return
        case ConnectedDisplaysChanged():
            logging.warning("Connected displays changed before the layout could be restored")
        case UnsupportedDisplayMode(connector):
            logging.warning("Cannot restore the layout: invalid mode for %s", connector)
        case _:
            assert_never(outcome)
