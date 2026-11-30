import json
import math
import os
import socket
from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]


def request(action: str, **values: object) -> Any:  # noqa: ANN401
    path = os.environ.get("HYPRDISPLAY_IPC_SOCKET") or str(
        Path(os.environ["XDG_RUNTIME_DIR"]) / "hyprdisplay.sock"
    )
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(path)
        connection.sendall((json.dumps({"action": action, **values}) + "\n").encode())
        with connection.makefile(encoding="utf-8") as stream:
            response = json.loads(stream.readline())
    if "error" in response:
        raise ValueError(response["error"])
    return response["result"]


class Window(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="Hyprdisplay")
        self.set_default_size(800, 600)
        self.displays = []
        self.changes = []
        self.selected = None
        self.drag_origin = None
        self.viewport: tuple[float, float, float] | None = None
        self.box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.box.set_margin_top(12)
        self.box.set_margin_bottom(12)
        self.box.set_margin_start(12)
        self.box.set_margin_end(12)
        self.set_child(self.box)
        self.canvas = Gtk.DrawingArea(
            hexpand=True, vexpand=True, content_width=600, content_height=350
        )
        self.canvas.set_draw_func(self.draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.drag_begin)
        drag.connect("drag-update", self.drag_update)
        drag.connect("drag-end", self.drag_end)
        self.canvas.add_controller(drag)
        self.box.append(self.canvas)
        self.mode = Gtk.DropDown()
        self.mode.connect("notify::selected", self.mode_changed)
        self.box.append(self.mode)
        row = Gtk.Box(spacing=8)
        self.layouts = Gtk.DropDown(hexpand=True)
        row.append(self.layouts)
        for label, callback in (
            ("Load", self.load),
            ("Refresh", self.refresh),
            ("Apply", self.apply),
        ):
            button = Gtk.Button(label=label)
            button.connect("clicked", callback)
            row.append(button)
        self.box.append(row)
        row = Gtk.Box(spacing=8)
        self.name = Gtk.Entry(placeholder_text="Layout name", hexpand=True)
        row.append(self.name)
        button = Gtk.Button(label="Save layout")
        button.connect("clicked", self.save)
        row.append(button)
        self.box.append(row)
        self.message = Gtk.Label(xalign=0, wrap=True)
        self.box.append(self.message)
        self.refresh()

    def execute(self, action: str, **values: object) -> Any:  # noqa: ANN401
        try:
            result = request(action, **values)
            self.message.set_text("")
            return result
        except (OSError, ValueError, KeyError) as error:
            self.message.set_text(str(error))
            return None

    def refresh(self, *_: object) -> None:
        state = self.execute("state")
        if state is None:
            return
        self.displays = state["displays"]
        self.changes = []
        for display in self.displays:
            settings = display["settings"]
            modes = display["available_modes"]
            try:
                mode = modes.index(settings["mode"])
            except ValueError:
                self.message.set_text(
                    f"Current mode is not available for {display['connector']}; "
                    "refresh after fixing it"
                )
                self.displays = []
                self.changes = []
                self.select(None)
                return
            self.changes.append(
                {
                    "connector": display["connector"],
                    "x": settings["position"]["x"],
                    "y": settings["position"]["y"],
                    "mode": mode,
                }
            )
        self.layouts.set_model(Gtk.StringList.new(state["layouts"]))
        self.select(0 if self.displays else None)
        self.canvas.queue_draw()

    def select(self, index: int | None) -> None:
        self.selected = None
        labels = []
        if index is not None:
            labels = [
                f"{mode['width']['value']} x {mode['height']['value']} @ "
                f"{mode['refresh_rate']['hertz']:g} Hz"
                for mode in self.displays[index]["available_modes"]
            ]
        self.mode.set_model(Gtk.StringList.new(labels))
        self.selected = index
        if index is not None:
            self.mode.set_selected(self.changes[index]["mode"])
        self.canvas.queue_draw()

    def mode_changed(self, *_: object) -> None:
        if self.selected is not None and self.mode.get_selected() < len(
            self.displays[self.selected]["available_modes"]
        ):
            self.changes[self.selected]["mode"] = self.mode.get_selected()
            self.canvas.queue_draw()

    def rectangles(
        self, width: int, height: int
    ) -> tuple[list[tuple[float, float, float, float]], float]:
        if not self.changes:
            return [], 1
        sizes = []
        for display, change in zip(self.displays, self.changes, strict=True):
            mode = display["available_modes"][change["mode"]]
            w, h = mode["width"]["value"], mode["height"]["value"]
            if display["settings"]["rotation"] in (90, 270):
                w, h = h, w
            scale = display["settings"]["scale"]["value"]
            sizes.append((w / scale, h / scale))
        left = min(c["x"] for c in self.changes)
        top = min(c["y"] for c in self.changes)
        right = max(c["x"] + size[0] for c, size in zip(self.changes, sizes, strict=True))
        bottom = max(c["y"] + size[1] for c, size in zip(self.changes, sizes, strict=True))
        factor = float(
            max(
                0.001,
                min((width - 40) / max(right - left, 1), (height - 40) / max(bottom - top, 1)),
            )
        )
        if self.viewport is not None:
            left, top, factor = self.viewport
        return [
            (
                20 + (c["x"] - left) * factor,
                20 + (c["y"] - top) * factor,
                size[0] * factor,
                size[1] * factor,
            )
            for c, size in zip(self.changes, sizes, strict=True)
        ], float(factor)

    def draw(self, _area: Gtk.DrawingArea, context: Any, width: int, height: int) -> None:  # noqa: ANN401
        rectangles, _ = self.rectangles(width, height)
        for index, (x, y, w, h) in enumerate(rectangles):
            context.set_source_rgb(
                *((0.2, 0.45, 0.75) if index == self.selected else (0.3, 0.3, 0.3))
            )
            context.rectangle(x, y, w, h)
            context.fill()
            context.set_source_rgb(1, 1, 1)
            context.move_to(x + 8, y + 20)
            context.show_text(self.displays[index]["connector"])

    def drag_begin(self, _: object, x: float, y: float) -> None:
        rectangles, factor = self.rectangles(self.canvas.get_width(), self.canvas.get_height())
        self.drag_origin = None
        for index in reversed(range(len(rectangles))):
            rx, ry, w, h = rectangles[index]
            inside_x = rx <= x <= rx + w
            inside_y = ry <= y <= ry + h
            if inside_x and inside_y:
                self.select(index)
                change = self.changes[index]
                self.drag_origin = (change["x"], change["y"], factor)
                self.viewport = (
                    change["x"] - (rx - 20) / factor,
                    change["y"] - (ry - 20) / factor,
                    factor,
                )
                break

    def drag_update(self, _: object, dx: float, dy: float) -> None:
        if self.drag_origin is not None and self.selected is not None:
            x, y, factor = self.drag_origin
            self.changes[self.selected]["x"] = math.floor(x + dx / factor)
            self.changes[self.selected]["y"] = math.floor(y + dy / factor)
            self.canvas.queue_draw()

    def drag_end(self, *_: object) -> None:
        self.drag_origin = None
        self.viewport = None
        self.canvas.queue_draw()

    def requested_displays(self) -> list[dict[str, object]]:
        return [
            change
            | {"identity": display["identity"], "mode": display["available_modes"][change["mode"]]}
            for display, change in zip(self.displays, self.changes, strict=True)
        ]

    def apply(self, *_: object) -> None:
        result = self.execute("apply", displays=self.requested_displays())
        if result is None and not self.message.get_text():
            self.refresh()

    def save(self, *_: object) -> None:
        self.execute("save", name=self.name.get_text(), displays=self.requested_displays())
        if not self.message.get_text():
            state = self.execute("state")
            if state is not None:
                self.layouts.set_model(Gtk.StringList.new(state["layouts"]))

    def load(self, *_: object) -> None:
        selected = self.layouts.get_selected_item()
        if selected is None:
            return
        changes = self.execute("load", name=selected.get_string())
        if changes is not None:
            self.changes = changes
            self.select(self.selected)


def main() -> None:
    app = Gtk.Application(application_id="org.hyprdisplay.Gui")
    app.connect("activate", lambda application: Window(application).present())
    app.run()


if __name__ == "__main__":
    main()
