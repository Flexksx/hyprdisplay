import fcntl
import json
import logging
import socketserver
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Protocol, cast, override

from pydantic import BaseModel, ConfigDict, TypeAdapter

from core.display import (
    Display,
    DisplayChange,
    DisplayIdentity,
    DisplayMode,
    DisplayScale,
    Position,
    Rotation,
)
from core.layout import Layout


class ReadLayoutState(Protocol):
    def __call__(self) -> Layout: ...


class ListLayoutNames(Protocol):
    def __call__(self, current: Layout, /) -> tuple[str, ...]: ...


class LoadNamedLayout(Protocol):
    def __call__(self, name: str | None, /) -> Layout: ...


class DeleteNamedLayout(Protocol):
    def __call__(self, name: str | None, /) -> tuple[str, ...]: ...


class ApplyLayout(Protocol):
    def __call__(self, changes: tuple[DisplayChange, ...], /) -> None: ...


class SaveNamedLayout(Protocol):
    def __call__(self, name: str, changes: tuple[DisplayChange, ...], /) -> None: ...


class DispatchRequest(Protocol):
    def __call__(self, request: dict[str, object], /) -> object: ...


class DisplayChangePayload(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    connector: str
    x: int
    y: int
    identity: DisplayIdentity
    mode: DisplayMode
    enabled: bool = True
    scale: DisplayScale | None = None
    rotation: Rotation | None = None

    def to_change(self) -> DisplayChange:
        return DisplayChange(
            connector=self.connector,
            identity=self.identity,
            mode=self.mode,
            position=Position(self.x, self.y),
            enabled=self.enabled,
            scale=self.scale,
            rotation=self.rotation,
        )


CHANGES = TypeAdapter(list[DisplayChangePayload])
DISPLAYS = TypeAdapter(tuple[Display, ...])


def _preview_display(display: Display) -> dict[str, object]:
    settings = display.settings
    return {
        "connector": display.connector,
        "x": settings.position.x,
        "y": settings.position.y,
        "mode": asdict(settings.mode),
        "enabled": display.enabled,
        "scale": asdict(settings.scale),
        "rotation": settings.rotation.value,
    }


def dispatch(
    request: dict[str, object],
    *,
    read_state: ReadLayoutState,
    names_for: ListLayoutNames,
    load_named: LoadNamedLayout,
    delete_named: DeleteNamedLayout,
    apply_layout: ApplyLayout,
    save_named: SaveNamedLayout,
) -> object:
    action = request.get("action")
    raw_name = request.get("name")
    name = raw_name if isinstance(raw_name, str) else None
    if action == "state":
        layout = read_state()
        return {
            "displays": DISPLAYS.dump_python(layout.displays, mode="json"),
            "layouts": list(names_for(layout)),
        }
    if action == "load":
        return [_preview_display(display) for display in load_named(name).displays]
    if action == "delete":
        names = delete_named(name)
        logging.info("Deleted layout: %s", name)
        return list(names)
    if action in ("apply", "save"):
        payload = CHANGES.validate_json(json.dumps(request.get("displays")))
        changes = tuple(item.to_change() for item in payload)
        if action == "apply":
            apply_layout(changes)
            logging.info("Applied layout for %s monitors", len(changes))
        else:
            save_named(name or "", changes)
            logging.info("Saved layout: %s", (name or "").strip())
        return None
    raise ValueError("Unknown action")


class Handler(socketserver.StreamRequestHandler):
    @override
    def handle(self) -> None:
        self.request.settimeout(5)
        try:
            data = self.rfile.readline(1_000_001)
            if len(data) > 1_000_000 or not data.endswith(b"\n"):
                raise ValueError("Invalid request length")
            request = json.loads(data)
            if not isinstance(request, dict):
                raise ValueError("Request must be an object")
            server = cast("Server", self.server)
            with server.lock:
                result = server.dispatch(request)
            response = {"result": result}
        except Exception as error:
            logging.exception("GUI request failed")
            response = {"error": str(error)}
        self.wfile.write((json.dumps(response) + "\n").encode())


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path: Path, lock: threading.RLock, dispatch: DispatchRequest) -> None:
        self.lock = lock
        self.dispatch = dispatch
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
