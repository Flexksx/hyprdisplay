import logging
import socket
import threading
from typing import Protocol


class ReconcileLayout(Protocol):
    def __call__(self, added_connector: str | None, /) -> None: ...


def listen(connection: socket.socket, lock: threading.RLock, reconcile: ReconcileLayout) -> None:
    with connection.makefile(encoding="utf-8") as stream:
        for event in stream:
            with lock:
                _handle_event(event, reconcile)


def _handle_event(event: str, reconcile: ReconcileLayout) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        logging.info("Monitor connected: %s", connector)
        reconcile(connector)
    elif separator and name == "monitorremoved":
        logging.info("Monitor disconnected: %s", connector)
        reconcile(None)
