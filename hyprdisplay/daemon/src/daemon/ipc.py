import fcntl
import json
import logging
import socketserver
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol, assert_never, cast, override

from pydantic import BaseModel, ConfigDict, TypeAdapter

from core_model.display import (
    Display,
    DisplayKey,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
    Position,
    Rotation,
    UnsupportedDisplayMode,
)
from core_model.layout import ConnectedDisplaysChanged, CustomLayoutKey, DefaultLayoutKey, Layout
from daemon.application.layout.use_cases import ApplyLayoutOutcome, LayoutApplied


class ReadLayoutState(Protocol):
    def __call__(self) -> tuple[Display, ...]: ...


class ListLayoutNames(Protocol):
    def __call__(self, current: tuple[Display, ...], /) -> tuple[str, ...]: ...


class LoadNamedLayout(Protocol):
    def __call__(self, key: CustomLayoutKey, /) -> tuple[Display, ...]: ...


class DeleteNamedLayout(Protocol):
    def __call__(self, key: CustomLayoutKey, /) -> tuple[str, ...]: ...


class ApplyLayout(Protocol):
    def __call__(self, layout: Layout[DefaultLayoutKey], /) -> ApplyLayoutOutcome: ...


class SaveNamedLayout(Protocol):
    def __call__(self, layout: Layout[CustomLayoutKey], /) -> None: ...


class DispatchRequest(Protocol):
    def __call__(self, request: dict[str, object], /) -> object: ...


@dataclass(frozen=True, slots=True)
class _RequestRejected:
    message: str


class MonitorPlacementPayload(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    x: int
    y: int
    key: DisplayKey
    mode: DisplayMode
    enabled: bool
    scale: DisplayScale
    rotation: Rotation

    def to_layout_entry(self) -> tuple[DisplayKey, DisplaySettings]:
        return (
            self.key,
            DisplaySettings(
                mode=self.mode,
                position=Position(self.x, self.y),
                scale=self.scale,
                rotation=self.rotation,
                enabled=self.enabled,
            ),
        )


MONITOR_PLACEMENTS = TypeAdapter(list[MonitorPlacementPayload])


def _display_state(display: Display) -> dict[str, object]:
    settings = asdict(display.settings)
    enabled = settings.pop("enabled")
    return {
        "key": asdict(display.key),
        "settings": settings,
        "available_modes": [asdict(mode) for mode in display.available_modes],
        "connector": display.connector,
        "enabled": enabled,
    }


def _preview_display(display: Display) -> dict[str, object]:
    settings = display.settings
    return {
        "connector": display.connector,
        "x": settings.position.x,
        "y": settings.position.y,
        "mode": asdict(settings.mode),
        "enabled": settings.enabled,
        "scale": asdict(settings.scale),
        "rotation": settings.rotation.value,
    }


def _apply_layout_request(
    layout: Layout[DefaultLayoutKey], apply_layout: ApplyLayout
) -> _RequestRejected | None:
    outcome = apply_layout(layout)
    match outcome:
        case LayoutApplied():
            logging.info("Applied layout for %s monitors", len(layout.displays))
            return None
        case ConnectedDisplaysChanged():
            return _RequestRejected("Connected displays have changed; refresh and try again")
        case UnsupportedDisplayMode(connector):
            return _RequestRejected(f"Invalid mode for {connector}")
    assert_never(outcome)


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
        displays = read_state()
        return {
            "displays": [_display_state(display) for display in displays],
            "layouts": list(names_for(displays)),
        }
    if action == "load":
        return [_preview_display(display) for display in load_named(CustomLayoutKey(name or ""))]
    if action == "delete":
        names = delete_named(CustomLayoutKey(name or ""))
        logging.info("Deleted layout: %s", name)
        return list(names)
    if action in ("apply", "save"):
        payload = MONITOR_PLACEMENTS.validate_json(json.dumps(request.get("displays")))
        entries = (item.to_layout_entry() for item in payload)
        if action == "apply":
            return _apply_layout_request(Layout(DefaultLayoutKey.KEY, entries), apply_layout)
        key = CustomLayoutKey(name or "")
        save_named(Layout(key, entries))
        logging.info("Saved layout: %s", key.name)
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
            response = (
                {"error": result.message}
                if isinstance(result, _RequestRejected)
                else {"result": result}
            )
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
