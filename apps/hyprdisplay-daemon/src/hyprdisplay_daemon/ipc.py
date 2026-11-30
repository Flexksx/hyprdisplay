import fcntl
import json
import logging
import socketserver
import threading
from dataclasses import replace
from pathlib import Path
from typing import cast, override

from pydantic import BaseModel, ConfigDict, TypeAdapter

from hyprdisplay_daemon.display.adapters import apply_displays, load_displays
from hyprdisplay_daemon.display.domain import (
    DisplayIdentity,
    DisplayMode,
    DisplayScale,
    Position,
    Rotation,
)
from hyprdisplay_daemon.layout.adapters import LAYOUTS, save_layout
from hyprdisplay_daemon.layout.domain import Layout
from hyprdisplay_daemon.settings import Settings


class DisplayChange(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    connector: str
    x: int
    y: int
    identity: DisplayIdentity
    mode: DisplayMode
    enabled: bool = True
    scale: DisplayScale | None = None
    rotation: Rotation | None = None


CHANGES = TypeAdapter(list[DisplayChange])
NAMED_LAYOUTS = TypeAdapter(dict[str, Layout])


def named_path() -> Path:
    return Settings().layout_path.with_name("named-layouts.json")


def named_layouts() -> dict[str, Layout]:
    path = named_path()
    return NAMED_LAYOUTS.validate_json(path.read_text()) if path.exists() else {}


def write_named_layouts(layouts: dict[str, Layout]) -> None:
    path = named_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(NAMED_LAYOUTS.dump_python(layouts, mode="json"), indent=2))
    temporary.replace(path)


def changed_layout(changes: list[DisplayChange]) -> Layout:
    displays = load_displays()
    if len(changes) != len(displays) or {c.connector for c in changes} != {
        d.connector for d in displays
    }:
        raise ValueError("Display list has changed; refresh and try again")
    updated = []
    for change in changes:
        display = next(d for d in displays if d.connector == change.connector)
        if change.identity != display.identity:
            raise ValueError(f"Display changed on {change.connector}; refresh and try again")
        if change.mode not in display.available_modes:
            raise ValueError(f"Invalid mode for {change.connector}")
        settings = replace(
            display.settings,
            position=Position(change.x, change.y),
            mode=change.mode,
            scale=change.scale if change.scale is not None else display.settings.scale,
            rotation=change.rotation if change.rotation is not None else display.settings.rotation,
        )
        updated.append(replace(display, settings=settings, enabled=change.enabled))
    return Layout(tuple(updated))


def dispatch(request: dict[str, object]) -> object:
    action = request.get("action")
    if action == "state":
        return {
            "displays": LAYOUTS.dump_python([Layout(tuple(load_displays()))], mode="json")[0][
                "displays"
            ],
            "layouts": sorted(named_layouts()),
        }
    if action == "load":
        name = request.get("name")
        layouts = named_layouts()
        if not isinstance(name, str) or name not in layouts:
            raise ValueError("Unknown layout")
        saved = layouts[name]
        current = load_displays()
        if saved.identity != frozenset(d.identity for d in current) or len(current) != len(
            saved.displays
        ):
            raise ValueError("Layout does not match connected displays")
        changes = []
        for display in current:
            previous = next(d for d in saved.displays if d.identity == display.identity)
            if previous.settings.mode not in display.available_modes:
                raise ValueError(f"Saved mode unavailable for {display.connector}")
            changes.append(
                {
                    "connector": display.connector,
                    "x": previous.settings.position.x,
                    "y": previous.settings.position.y,
                    "mode": LAYOUTS.dump_python([Layout((previous,))], mode="json")[0]["displays"][
                        0
                    ]["settings"]["mode"],
                    "enabled": previous.enabled,
                    "scale": {"value": previous.settings.scale.value},
                    "rotation": previous.settings.rotation.value,
                }
            )
        return changes
    if action == "delete":
        name = request.get("name")
        layouts = named_layouts()
        if not isinstance(name, str) or name not in layouts:
            raise ValueError("Unknown layout")
        del layouts[name]
        write_named_layouts(layouts)
        logging.info("Deleted layout: %s", name)
        return sorted(layouts)
    if action in ("apply", "save"):
        layout = changed_layout(CHANGES.validate_json(json.dumps(request.get("displays"))))
        if action == "apply":
            apply_displays(layout.displays)
            save_layout(layout)
            logging.info("Applied layout for %s monitors", len(layout.displays))
        else:
            name = request.get("name")
            if not isinstance(name, str) or not name.strip():
                raise ValueError("Layout name must not be empty")
            layouts = named_layouts()
            layouts[name.strip()] = layout
            write_named_layouts(layouts)
            logging.info("Saved layout: %s", name.strip())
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
            with cast("Server", self.server).lock:
                result = dispatch(request)
            response = {"result": result}
        except Exception as error:
            logging.exception("GUI request failed")
            response = {"error": str(error)}
        self.wfile.write((json.dumps(response) + "\n").encode())


class Server(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

    def __init__(self, path: Path, lock: threading.RLock) -> None:
        self.lock = lock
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
