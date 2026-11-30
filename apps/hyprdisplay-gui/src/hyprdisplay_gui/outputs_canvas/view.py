import math
from collections.abc import Callable
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from hyprdisplay_gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from hyprdisplay_gui.outputs_canvas.snapping import snap_position  # noqa: E402

SNAP_DISTANCE = 12


class LayoutCanvas(Gtk.DrawingArea):
    def __init__(
        self, controller: OutputsCanvasController, select_display: Callable[[int], None]
    ) -> None:
        super().__init__(hexpand=True, vexpand=True, content_width=600, content_height=350)
        self.controller = controller
        self.select_display = select_display
        self.drag_origin = None
        self.viewport: tuple[float, float, float] | None = None
        self.set_draw_func(self.draw)
        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", self.drag_begin)
        drag.connect("drag-update", self.drag_update)
        drag.connect("drag-end", self.drag_end)
        self.add_controller(drag)

    def rectangles(
        self, width: int, height: int
    ) -> tuple[list[tuple[float, float, float, float]], float]:
        if not self.controller.model.changes:
            return [], 1
        sizes = []
        for display, change in zip(
            self.controller.model.displays, self.controller.model.changes, strict=True
        ):
            mode = display["available_modes"][change["mode"]]
            w, h = mode["width"]["value"], mode["height"]["value"]
            if change["rotation"] in (90, 270):
                w, h = h, w
            scale = change["scale"]["value"]
            sizes.append((w / scale, h / scale))
        left = min(c["x"] for c in self.controller.model.changes)
        top = min(c["y"] for c in self.controller.model.changes)
        right = max(
            c["x"] + size[0] for c, size in zip(self.controller.model.changes, sizes, strict=True)
        )
        bottom = max(
            c["y"] + size[1] for c, size in zip(self.controller.model.changes, sizes, strict=True)
        )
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
            for c, size in zip(self.controller.model.changes, sizes, strict=True)
        ], float(factor)

    def draw(self, _area: Gtk.DrawingArea, context: Any, width: int, height: int) -> None:  # noqa: ANN401
        rectangles, _ = self.rectangles(width, height)
        for index, (x, y, w, h) in enumerate(rectangles):
            selected = index == self.controller.model.selected
            enabled = self.controller.model.changes[index]["enabled"]
            context.set_source_rgb(*((0.2, 0.45, 0.75) if selected else (0.5, 0.5, 0.5)))
            context.rectangle(x, y, w, h)
            if enabled:
                context.fill()
            else:
                context.set_line_width(2)
                context.stroke()
                continue
            context.set_source_rgb(1, 1, 1)
            context.move_to(x + 8, y + 20)
            context.show_text(self.controller.model.displays[index]["connector"])

    def drag_begin(self, _: object, x: float, y: float) -> None:
        rectangles, factor = self.rectangles(self.get_width(), self.get_height())
        self.drag_origin = None
        for index in reversed(range(len(rectangles))):
            rx, ry, w, h = rectangles[index]
            inside_x = rx <= x <= rx + w
            inside_y = ry <= y <= ry + h
            if inside_x and inside_y:
                self.select_display(index)
                change = self.controller.model.changes[index]
                self.drag_origin = (change["x"], change["y"], factor)
                self.viewport = (
                    change["x"] - (rx - 20) / factor,
                    change["y"] - (ry - 20) / factor,
                    factor,
                )
                break

    def drag_update(self, _: object, dx: float, dy: float) -> None:
        if self.drag_origin is not None and self.controller.model.selected is not None:
            x, y, factor = self.drag_origin
            selected = self.controller.model.selected
            rectangles, _ = self.rectangles(self.get_width(), self.get_height())
            logical = [
                (change["x"], change["y"], rect[2] / factor, rect[3] / factor)
                for change, rect in zip(self.controller.model.changes, rectangles, strict=True)
            ]
            position = snap_position(
                logical,
                selected,
                math.floor(x + dx / factor),
                math.floor(y + dy / factor),
                SNAP_DISTANCE / factor,
            )
            self.controller.move(selected, *position)
            self.queue_draw()

    def drag_end(self, *_: object) -> None:
        self.drag_origin = None
        self.viewport = None
        self.queue_draw()
