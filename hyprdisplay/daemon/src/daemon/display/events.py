import logging
import socket
import threading
from collections.abc import Callable


def listen(
    connection: socket.socket, lock: threading.RLock, reconcile: Callable[[str | None], None]
) -> None:
    with connection.makefile(encoding="utf-8") as stream:
        for event in stream:
            with lock:
                _handle_event(event, reconcile)


def _handle_event(event: str, reconcile: Callable[[str | None], None]) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        logging.info("Monitor connected: %s", connector)
        reconcile(connector)
    elif separator and name == "monitorremoved":
        logging.info("Monitor disconnected: %s", connector)
        reconcile(None)
