import argparse
import logging
import socket
import subprocess
import threading

from hyprdisplay_daemon.display.adapters import apply_displays, load_displays
from hyprdisplay_daemon.display.domain import Display, Position
from hyprdisplay_daemon.ipc import Server
from hyprdisplay_daemon.layout.adapters import load_layout, save_layout
from hyprdisplay_daemon.layout.application import connected_layout, reposition_display
from hyprdisplay_daemon.settings import Settings


def handle_event(event: str) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        logging.info("Monitor connected: %s", connector)
        layout = connected_layout(load_displays, load_layout, connector)
        apply_event_layout(layout.displays)
    elif separator and name == "monitorremoved":
        logging.info("Monitor disconnected: %s", connector)
        layout = connected_layout(load_displays, load_layout)
        apply_event_layout(layout.displays)


def apply_event_layout(displays: tuple[Display, ...]) -> None:
    try:
        apply_displays(displays)
    except subprocess.CalledProcessError, RuntimeError:
        before = {display.connector for display in displays}
        after = {display.connector for display in load_displays()}
        if before == after:
            raise
        logging.info("Monitors changed while applying a layout; processing the next event")


def listen(connection: socket.socket, lock: threading.RLock) -> None:
    for event in connection.makefile(encoding="utf-8"):
        with lock:
            handle_event(event)


def initialize_layout() -> None:
    displays = load_displays()
    logging.info("Detected monitors: %s", ", ".join(d.connector for d in displays) or "none")
    if not displays:
        return
    saved = load_layout(frozenset(display.identity for display in displays))
    layout = connected_layout(lambda: displays, load_layout)
    if saved is None:
        save_layout(layout)
        logging.info("Saved current layout")
    else:
        apply_displays(layout.displays)
        logging.info("Restored saved layout")


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage display layouts.")
    commands = parser.add_subparsers(dest="command")
    reposition = commands.add_parser("reposition")
    reposition.add_argument("connector")
    reposition.add_argument("x", type=int)
    reposition.add_argument("y", type=int)
    args = parser.parse_args()
    if args.command == "reposition":
        layout = reposition_display(
            load_displays, load_layout, save_layout, args.connector, Position(args.x, args.y)
        )
        apply_displays(layout.displays)
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    settings = Settings()
    lock = threading.RLock()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(str(settings.event_socket_path()))
        with Server(settings.ipc_socket, lock) as server:
            initialize_layout()
            logging.info("GUI socket listening at %s", settings.ipc_socket)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                listen(connection, lock)
            finally:
                server.shutdown()
                thread.join()
                settings.ipc_socket.unlink(missing_ok=True)
    raise ConnectionError("Hyprland event socket closed")


if __name__ == "__main__":
    main()
