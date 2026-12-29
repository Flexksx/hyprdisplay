import socket

from pydantic import BaseModel

from gui.settings import Settings
from protocol import Failure, Request, encode_request, parse_reply


def request[Reply: BaseModel](
    message: Request, *, reply_type: type[Reply], settings: Settings
) -> Reply | Failure:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(settings.gui_timeout)
        connection.connect(str(settings.ipc_socket))
        connection.sendall(encode_request(message))
        with connection.makefile("rb") as stream:
            data = stream.readline()
    return parse_reply(data, reply_type)
