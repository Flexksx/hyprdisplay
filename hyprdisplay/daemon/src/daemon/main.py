import argparse
import logging
import socket
import threading
from functools import partial

from core_model.display import Position
from daemon.application.display.ports import ApplyDisplays, LoadDisplaySetup
from daemon.application.layout import use_cases as layouts
from daemon.application.layout.use_cases import StartupAction
from daemon.hyprland.commands import apply_displays, apply_event_layout, read_display_setup
from daemon.hyprland.events import listen
from daemon.ipc import Server, dispatch
from daemon.layout import NamedLayoutFile, RememberedLayoutFile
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
    load_setup: LoadDisplaySetup = partial(read_display_setup, settings.hyprctl)
    apply_to_hyprland: ApplyDisplays = partial(apply_displays, executable=settings.hyprctl)
    if args.command == "reposition":
        layouts.reposition(
            args.connector,
            Position(args.x, args.y),
            load_display_setup=load_setup,
            apply_displays=apply_to_hyprland,
            read_remembered=remembered.read,
            write_remembered=remembered.write,
        )
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    named = NamedLayoutFile(settings.layout_path.with_name("named-layouts.json"))
    dispatch_request = partial(
        dispatch,
        read_state=partial(
            layouts.state, load_display_setup=load_setup, read_remembered=remembered.read
        ),
        names_for=partial(layouts.named_layouts, read_named=named.read),
        load_named=partial(
            layouts.load_named, load_display_setup=load_setup, read_named=named.read
        ),
        delete_named=partial(
            layouts.delete_named,
            load_display_setup=load_setup,
            read_named=named.read,
            write_named=named.write,
        ),
        apply_layout=partial(
            layouts.apply,
            load_display_setup=load_setup,
            apply_displays=apply_to_hyprland,
            read_remembered=remembered.read,
            write_remembered=remembered.write,
        ),
        save_named=partial(
            layouts.save_named,
            load_display_setup=load_setup,
            read_named=named.read,
            write_named=named.write,
        ),
    )
    handle_display_setup_change = partial(
        layouts.handle_display_setup_change,
        load_display_setup=load_setup,
        apply_displays=partial(apply_event_layout, executable=settings.hyprctl),
        read_remembered=remembered.read,
    )
    lock = threading.RLock()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(str(settings.event_socket_path()))
        with Server(settings.ipc_socket, lock, dispatch_request) as server:
            setup = load_setup()
            logging.info(
                "Detected monitors: %s", ", ".join(d.connector for d in setup.displays) or "none"
            )
            startup = layouts.initialize(
                setup,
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
                listen(connection, lock, handle_display_setup_change)
            finally:
                server.shutdown()
                thread.join()
                settings.ipc_socket.unlink(missing_ok=True)
    raise ConnectionError("Hyprland event socket closed")


if __name__ == "__main__":
    main()
