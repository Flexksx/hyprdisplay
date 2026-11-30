import json
import socket
from typing import Any

from hyprdisplay_gui.settings import Settings


def request(action: str, *, settings: Settings, **values: object) -> Any:  # noqa: ANN401
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(settings.gui_timeout)
        connection.connect(str(settings.ipc_socket))
        connection.sendall((json.dumps({"action": action, **values}) + "\n").encode())
        with connection.makefile(encoding="utf-8") as stream:
            response = json.loads(stream.readline())
    if "error" in response:
        raise ValueError(response["error"])
    return response["result"]
