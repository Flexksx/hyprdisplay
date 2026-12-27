import argparse
import logging
import socket
import threading
from functools import partial

from core.display import Position
from core.layout.application import use_cases as live_layouts
from core.layout.application.use_cases import StartupAction
from core.saved_layouts import use_cases as saved_layouts
from daemon.display.events import listen
from daemon.display.hyprland import apply_displays, apply_event_layout, load_displays
from daemon.ipc import Server, dispatch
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
    apply_to_hyprland = partial(apply_displays, executable=settings.hyprctl)
    if args.command == "reposition":
        live_layouts.reposition(
            args.connector,
            Position(args.x, args.y),
            load_displays=load,
            apply_displays=apply_to_hyprland,
            read_remembered=remembered.read,
            write_remembered=remembered.write,
        )
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    named = NamedLayoutFile(settings.layout_path.with_name("named-layouts.json"))
    connected = partial(live_layouts.connected, load_displays=load)
    dispatch_request = partial(
        dispatch,
        read_state=partial(live_layouts.state, load_displays=load, read_remembered=remembered.read),
        names_for=partial(saved_layouts.names_for, read_named=named.read),
        load_named=partial(saved_layouts.load, connected=connected, read_named=named.read),
        delete_named=partial(
            saved_layouts.delete,
            connected=connected,
            read_named=named.read,
            write_named=named.write,
        ),
        apply_layout=partial(
            live_layouts.apply,
            load_displays=load,
            apply_displays=apply_to_hyprland,
            read_remembered=remembered.read,
            write_remembered=remembered.write,
        ),
        save_named=partial(
            saved_layouts.save, connected=connected, read_named=named.read, write_named=named.write
        ),
    )
    reconcile = partial(
        live_layouts.reconcile,
        load_displays=load,
        apply_displays=partial(apply_event_layout, executable=settings.hyprctl),
        read_remembered=remembered.read,
    )
    lock = threading.RLock()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(str(settings.event_socket_path()))
        with Server(settings.ipc_socket, lock, dispatch_request) as server:
            displays = load()
            logging.info(
                "Detected monitors: %s", ", ".join(d.connector for d in displays) or "none"
            )
            startup = live_layouts.initialize(
                displays,
                apply_displays=apply_to_hyprland,
                read_remembered=remembered.read,
                write_remembered=remembered.write,
            )
            if startup is StartupAction.SAVED:
                logging.info("Saved current layout")
            elif startup is StartupAction.RESTORED:
                logging.info("Restored saved layout")
            logging.info("GUI socket listening at %s", settings.ipc_socket)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                listen(connection, lock, reconcile)
            finally:
                server.shutdown()
                thread.join()
                settings.ipc_socket.unlink(missing_ok=True)
    raise ConnectionError("Hyprland event socket closed")


if __name__ == "__main__":
    main()
