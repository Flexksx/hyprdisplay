import argparse
import logging
import socket
import threading

from core_model.display import Position
from daemon import tray
from daemon.hyprland_events import listen
from daemon.ipc import Server
from daemon.layouts import service as layouts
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
    if args.command == "reposition":
        layouts.reposition(
            args.connector,
            Position(args.x, args.y),
            hyprctl=settings.hyprctl,
            layout_path=settings.layout_path,
        )
        return
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    lock = threading.RLock()
    session = layouts.ProfileSession()
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.connect(str(settings.event_socket_path()))
        with Server(settings, lock, session) as server:
            layouts.initialize(hyprctl=settings.hyprctl, layout_path=settings.layout_path)
            logging.info("GUI socket listening at %s", settings.ipc_socket)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            threading.Thread(
                target=tray.run,
                args=(settings, session, lock),
                name="hyprdisplay-tray",
                daemon=True,
            ).start()
            try:
                listen(connection, lock, settings, session)
            finally:
                server.shutdown()
                thread.join()
                settings.ipc_socket.unlink(missing_ok=True)
    raise ConnectionError("Hyprland event socket closed")


if __name__ == "__main__":
    main()
