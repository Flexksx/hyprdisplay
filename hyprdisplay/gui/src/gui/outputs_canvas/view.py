import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from gui.layout_editor import DisplayDraft  # noqa: E402
from gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from gui.outputs_canvas.snapping import snap_position  # noqa: E402

SNAP_DISTANCE = 12
DISPLAY_FILL_ALPHA = 0.14
SELECTED_FILL_ALPHA = 0.32
DISABLED_ALPHA = 0.65


@dataclass(frozen=True)
class Idle:
    pass


@dataclass(frozen=True)
class Dragging:
    index: int
    draft: DisplayDraft
    origin: tuple[float, float]
    viewport: tuple[float, float, float]


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class LayoutCanvas(Gtk.DrawingArea):
    __gtype_name__ = "HyprdisplayLayoutCanvas"

    def __init__(
        self, controller: OutputsCanvasController, select_display: Callable[[int], None]
    ) -> None:
        super().__init__()
        self.controller = controller
        self.select_display = select_display
        self.drag: Idle | Dragging = Idle()
        self.set_draw_func(self.draw)

    def rectangles(
        self, width: int, height: int
    ) -> tuple[list[tuple[float, float, float, float]], float]:
        drafts = self.controller.model.drafts
        if not drafts:
            return [], 1
        sizes = []
        for draft in drafts:
            display, change = draft.display, draft.change
            mode = display["available_modes"][change.mode]
            w, h = mode["width"]["value"], mode["height"]["value"]
            if change.rotation in (90, 270):
                w, h = h, w
            scale = change.scale.value
            sizes.append((w / scale, h / scale))
        left = min(draft.change.x for draft in drafts)
        top = min(draft.change.y for draft in drafts)
        right = max(draft.change.x + size[0] for draft, size in zip(drafts, sizes, strict=True))
        bottom = max(draft.change.y + size[1] for draft, size in zip(drafts, sizes, strict=True))
        factor = float(
            max(
                0.001,
                min((width - 40) / max(right - left, 1), (height - 40) / max(bottom - top, 1)),
            )
        )
        if isinstance(self.drag, Dragging):
            left, top, factor = self.drag.viewport
        return [
            (
                20 + (draft.change.x - left) * factor,
                20 + (draft.change.y - top) * factor,
                size[0] * factor,
                size[1] * factor,
            )
            for draft, size in zip(drafts, sizes, strict=True)
        ], float(factor)

    def stacking_order(self) -> list[int]:
        selected = self.controller.model.selected
        order = [index for index in range(len(self.controller.model.drafts)) if index != selected]
        if selected is not None:
            order.append(selected)
        return order

    def draw(self, _area: Gtk.DrawingArea, context: Any, width: int, height: int) -> None:  # noqa: ANN401
        rectangles, _ = self.rectangles(width, height)
        color = self.get_color()
        foreground = (color.red, color.green, color.blue)
        for index in self.stacking_order():
            x, y, w, h = rectangles[index]
            selected = index == self.controller.model.selected
            enabled = self.controller.model.drafts[index].change.enabled
            context.rectangle(x, y, w, h)
            if enabled:
                context.set_source_rgba(
                    *foreground, SELECTED_FILL_ALPHA if selected else DISPLAY_FILL_ALPHA
                )
                context.fill_preserve()
            if selected or not enabled:
                context.set_source_rgba(*foreground, 1.0 if selected else DISABLED_ALPHA)
                context.set_line_width(2)
                context.stroke()
            else:
                context.new_path()
            context.set_source_rgba(*foreground, 1.0 if enabled else DISABLED_ALPHA)
            context.move_to(x + 8, y + 20)
            connector = self.controller.model.drafts[index].display["connector"]
            context.show_text(connector if enabled else f"{connector} (disabled)")

    @Gtk.Template.Callback()
    def drag_begin(self, _: object, x: float, y: float) -> None:
        rectangles, factor = self.rectangles(self.get_width(), self.get_height())
        self.drag = Idle()
        for index in reversed(self.stacking_order()):
            rx, ry, w, h = rectangles[index]
            inside_x = rx <= x <= rx + w
            inside_y = ry <= y <= ry + h
            if inside_x and inside_y:
                self.select_display(index)
                change = self.controller.model.drafts[index].change
                self.drag = Dragging(
                    index,
                    self.controller.model.drafts[index],
                    (change.x, change.y),
                    (change.x - (rx - 20) / factor, change.y - (ry - 20) / factor, factor),
                )
                break

    @Gtk.Template.Callback()
    def drag_update(self, _: object, dx: float, dy: float) -> None:
        drag = self.drag
        if isinstance(drag, Dragging) and self.controller.model.selected == drag.index:
            if self.controller.model.drafts[drag.index] is not drag.draft:
                self.drag = Idle()
                return
            x, y = drag.origin
            factor = drag.viewport[2]
            selected = drag.index
            rectangles, _ = self.rectangles(self.get_width(), self.get_height())
            logical = [
                (draft.change.x, draft.change.y, rect[2] / factor, rect[3] / factor)
                for draft, rect in zip(self.controller.model.drafts, rectangles, strict=True)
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

    @Gtk.Template.Callback()
    def drag_end(self, *_: object) -> None:
        self.drag = Idle()
        self.queue_draw()
