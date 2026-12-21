import fcntl
import json
import logging
import socketserver
import threading
from dataclasses import asdict
from pathlib import Path
from typing import cast, override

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
from core.layout.use_cases import LiveLayouts
from core.saved_layouts.use_cases import SavedLayouts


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


def dispatch(request: dict[str, object], live: LiveLayouts, saved: SavedLayouts) -> object:
    action = request.get("action")
    raw_name = request.get("name")
    name = raw_name if isinstance(raw_name, str) else None
    if action == "state":
        layout = live.state()
        return {
            "displays": DISPLAYS.dump_python(layout.displays, mode="json"),
            "layouts": list(saved.names_for(layout)),
        }
    if action == "load":
        return [_preview_display(display) for display in saved.load(name).displays]
    if action == "delete":
        names = saved.delete(name)
        logging.info("Deleted layout: %s", name)
        return list(names)
    if action in ("apply", "save"):
        payload = CHANGES.validate_json(json.dumps(request.get("displays")))
        changes = tuple(item.to_change() for item in payload)
        if action == "apply":
            live.apply(changes)
            logging.info("Applied layout for %s monitors", len(changes))
        else:
            saved.save(name or "", changes)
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
                result = dispatch(request, server.live, server.saved)
            response = {"result": result}
        except Exception as error:
            logging.exception("GUI request failed")
            response = {"error": str(error)}
        self.wfile.write((json.dumps(response) + "\n").encode())


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(
        self, path: Path, lock: threading.RLock, live: LiveLayouts, saved: SavedLayouts
    ) -> None:
        self.lock = lock
        self.live = live
        self.saved = saved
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
