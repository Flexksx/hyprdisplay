import argparse
import logging
import socket
import threading

from hyprdisplay_daemon.display.adapters import apply_displays, load_displays
from hyprdisplay_daemon.display.domain import Position
from hyprdisplay_daemon.ipc import Server
from hyprdisplay_daemon.layout.adapters import load_layout, save_layout
from hyprdisplay_daemon.layout.application import connected_layout, reposition_display
from hyprdisplay_daemon.settings import Settings


def handle_event(event: str) -> None:
    name, separator, connector = event.rstrip("\n").partition(">>")
    if separator and name == "monitoradded":
        layout = connected_layout(load_displays, load_layout, connector)
        apply_displays(layout.displays)
    elif separator and name == "monitorremoved":
        layout = connected_layout(load_displays, load_layout)
        apply_displays(layout.displays)


def listen(connection: socket.socket, lock: threading.RLock) -> None:
    for event in connection.makefile(encoding="utf-8"):
        with lock:
            handle_event(event)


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
