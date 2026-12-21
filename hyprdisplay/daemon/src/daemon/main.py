import argparse
import logging
import socket
import threading
from functools import partial

from core.display import Position
from core.layout.use_cases import LiveLayouts, StartupAction
from core.saved_layouts.use_cases import SavedLayouts
from daemon.display.events import listen
from daemon.display.hyprland import apply_displays, apply_event_layout, load_displays
from daemon.ipc import Server
from daemon.layout import RememberedLayoutFile
from daemon.saved_layouts import NamedLayoutFile
from daemon.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage display layouts.")
    commands = parser.add_subparsers(dest="command")
    reposition = commands.add_parser("reposition")
    reposition.add_argument("connector")
    reposition.add_argument("x", type=int)
    reposition.add_argument("y", type=int)
    args = parser.parse_args()
    settings = Settings()
    remembered = RememberedLayoutFile(settings.layout_path)
    load = partial(load_displays, settings.hyprctl)
    layouts = LiveLayouts(
        load_displays=load,
        apply_displays=partial(apply_displays, executable=settings.hyprctl),
        remembered=remembered,
    )
    if args.command == "reposition":
        layouts.reposition(args.connector, Position(args.x, args.y))
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    saved = SavedLayouts(
        connected=layouts.connected,
        store=NamedLayoutFile(settings.layout_path.with_name("named-layouts.json")),
    )
    event_layouts = LiveLayouts(
        load_displays=load,
        apply_displays=partial(apply_event_layout, executable=settings.hyprctl),
        remembered=remembered,
    )
    lock = threading.RLock()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(str(settings.event_socket_path()))
        with Server(settings.ipc_socket, lock, layouts, saved) as server:
            displays = load()
            logging.info(
                "Detected monitors: %s", ", ".join(d.connector for d in displays) or "none"
            )
            startup = layouts.initialize(displays)
            if startup is StartupAction.SAVED:
                logging.info("Saved current layout")
            elif startup is StartupAction.RESTORED:
                logging.info("Restored saved layout")
            logging.info("GUI socket listening at %s", settings.ipc_socket)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                listen(connection, lock, event_layouts.reconcile)
            finally:
                server.shutdown()
                thread.join()
                settings.ipc_socket.unlink(missing_ok=True)
    raise ConnectionError("Hyprland event socket closed")


if __name__ == "__main__":
    main()
