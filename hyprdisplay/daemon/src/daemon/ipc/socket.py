import fcntl
import logging
import socketserver
import threading
from subprocess import CalledProcessError
from typing import cast, override

from pydantic import ValidationError

from daemon.displays.hyprland import MonitorRuleRejectedError
from daemon.ipc.messages import REQUEST, Failure, FailureCode, Request, Response
from daemon.ipc.server import dispatch
from daemon.layouts.service import ProfileSession
from daemon.settings import Settings

REQUEST_TIMEOUT_SECONDS: int = 5
MAX_REQUEST_BYTES: int = 1_000_000


class Handler(socketserver.StreamRequestHandler):
    @override
    def handle(self) -> None:
        self.request.settimeout(REQUEST_TIMEOUT_SECONDS)
        response: Response = self.read_response()
        self.wfile.write(response.model_dump_json().encode() + b"\n")

    def read_response(self) -> Response:
        try:
            data: bytes = self.rfile.readline(MAX_REQUEST_BYTES + 1)
            if len(data) > MAX_REQUEST_BYTES or not data.endswith(b"\n"):
                return Failure(code=FailureCode.INVALID_REQUEST, error="Invalid request length")
            request: Request = REQUEST.validate_json(data)
        except (ValidationError, TimeoutError) as error:
            return Failure(code=FailureCode.INVALID_REQUEST, error=str(error))

        server: Server = cast("Server", self.server)
        try:
            with server.lock:
                return dispatch(
                    request,
                    session=server.session,
                    hyprctl=server.settings.hyprctl,
                    layout_path=server.settings.layout_path,
                )
        except (OSError, ValidationError, CalledProcessError, MonitorRuleRejectedError) as error:
            logging.exception("GUI operation failed")
            return Failure(code=FailureCode.OPERATION_FAILED, error=str(error))
        except ValueError as error:
            return Failure(code=FailureCode.REJECTED, error=str(error))


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, settings: Settings, lock: threading.RLock, session: ProfileSession) -> None:
        self.lock = lock
        self.settings = settings
        self.session = session
        path = settings.ipc_socket
        self.lock_file = path.with_suffix(".lock").open("a")
        try:
            fcntl.flock(self.lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            if path.is_socket():
                path.unlink()
            super().__init__(str(path), Handler)
            path.chmod(0o600)
        except BaseException:
            self.lock_file.close()
            raise

    @override
    def server_close(self) -> None:
        super().server_close()
        self.lock_file.close()
