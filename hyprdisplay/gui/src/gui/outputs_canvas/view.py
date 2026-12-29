import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, Gtk, Pango, PangoCairo  # noqa: E402  # ty: ignore[missing-module-member]

from core_model.display import DisplayKey  # noqa: E402
from gui.layout_editor import (  # noqa: E402
    EditorState,
    selected_draft,
)
from gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from gui.outputs_canvas.geometry import (  # noqa: E402
    CANVAS_MARGIN,
    LayoutGeometry,
    Viewport,
    layout_geometry,
    logical_rectangles,
    snap_guides,
    viewport_for_drag,
)
from gui.outputs_canvas.snapping import snap_position  # noqa: E402

SNAP_DISTANCE = 12
KEYBOARD_STEP = 10
DISPLAY_FILL_ALPHA = 0.14
HOVER_FILL_ALPHA = 0.24
SELECTED_FILL_ALPHA = 0.32
DISABLED_FILL_ALPHA = 0.05
DISABLED_STROKE_ALPHA = 0.65
NORMAL_STROKE_ALPHA = 0.35
GUIDE_ALPHA = 0.5
LABEL_PADDING_X = 8.0
LABEL_PADDING_Y = 6.0
KEY_MOVES = {
    Gdk.KEY_Left: (-KEYBOARD_STEP, 0),
    Gdk.KEY_Right: (KEYBOARD_STEP, 0),
    Gdk.KEY_Up: (0, -KEYBOARD_STEP),
    Gdk.KEY_Down: (0, KEYBOARD_STEP),
}


def _contains(rectangle: tuple[float, float, float, float], x: float, y: float) -> bool:
    left, top, width, height = rectangle
    inside_x = left <= x <= left + width
    inside_y = top <= y <= top + height
    return inside_x and inside_y


@dataclass(frozen=True, slots=True)
class Idle:
    pass


@dataclass(frozen=True, slots=True)
class Dragging:
    index: int
    key: DisplayKey
    origin: tuple[int, int]
    viewport: Viewport


@Gtk.Template(filename=str(Path(__file__).with_suffix(".ui")))
class LayoutCanvas(Gtk.DrawingArea):
    __gtype_name__ = "HyprdisplayLayoutCanvas"

    def __init__(
        self,
        controller: OutputsCanvasController,
        select_display: Callable[[int], None],
        changed: Callable[[EditorState], None],
    ) -> None:
        super().__init__()
        self.controller = controller
        self.select_display = select_display
        self.changed = changed
        self.drag: Idle | Dragging = Idle()
        self.hover_index: int | None = None
        self.set_draw_func(self.draw)

    def geometry(self, width: int, height: int) -> LayoutGeometry:
        viewport = self.drag.viewport if isinstance(self.drag, Dragging) else None
        return layout_geometry(self.controller.model.drafts, width, height, viewport=viewport)

    def stacking_order(self) -> list[int]:
        selected = self.controller.model.selected
        order = [index for index in range(len(self.controller.model.drafts)) if index != selected]
        if selected is not None:
            order.append(selected)
        return order

    def _hit_test(self, x: float, y: float) -> int | None:
        drafts = self.controller.model.drafts
        if not drafts:
            return None
        geometry = self.geometry(self.get_width(), self.get_height())
        for index in reversed(self.stacking_order()):
            if _contains(geometry.rectangles[index], x, y):
                return index
        return None

    def _draw_label(
        self,
        context: Any,  # noqa: ANN401
        text: str,
        x: float,
        y: float,
        width: float,
        height: float,
        foreground: tuple[float, float, float],
        alpha: float,
    ) -> None:
        layout = self.create_pango_layout(text)
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        layout.set_width(int(max(width - 2 * LABEL_PADDING_X, 0) * Pango.SCALE))
        context.save()
        context.rectangle(x, y, width, height)
        context.clip()
        context.set_source_rgba(*foreground, alpha)
        context.move_to(x + LABEL_PADDING_X, y + LABEL_PADDING_Y)
        PangoCairo.show_layout(context, layout)
        context.restore()

    def _draw_empty(
        self,
        context: Any,  # noqa: ANN401
        foreground: tuple[float, float, float],
        width: int,
        height: int,
    ) -> None:
        layout = self.create_pango_layout("No displays connected\nConnect a display and refresh")
        layout.set_alignment(Pango.Alignment.CENTER)
        layout.set_width(max(width, 0) * Pango.SCALE)
        _, text_height = layout.get_pixel_size()
        context.set_source_rgba(*foreground, 0.6)
        context.move_to(0, max((height - text_height) / 2, 0))
        PangoCairo.show_layout(context, layout)

    def _draw_guides(
        self,
        context: Any,  # noqa: ANN401
        foreground: tuple[float, float, float],
        viewport: Viewport,
        width: int,
        height: int,
    ) -> None:
        drag = self.drag
        if not isinstance(drag, Dragging) or self.controller.model.selected != drag.index:
            return
        guides = snap_guides(logical_rectangles(self.controller.model.drafts), drag.index)
        context.save()
        context.set_source_rgba(*foreground, GUIDE_ALPHA)
        context.set_line_width(1)
        context.set_dash([4.0, 4.0])
        for guide_x in guides.vertical:
            screen_x = CANVAS_MARGIN + (guide_x - viewport.left) * viewport.factor
            context.move_to(screen_x, 0)
            context.line_to(screen_x, height)
        for guide_y in guides.horizontal:
            screen_y = CANVAS_MARGIN + (guide_y - viewport.top) * viewport.factor
            context.move_to(0, screen_y)
            context.line_to(width, screen_y)
        context.stroke()
        context.restore()

    def draw(self, _area: Gtk.DrawingArea, context: Any, width: int, height: int) -> None:  # noqa: ANN401
        color = self.get_color()
        foreground = (color.red, color.green, color.blue)
        drafts = self.controller.model.drafts
        if not drafts:
            self._draw_empty(context, foreground, width, height)
            return
        geometry = self.geometry(width, height)
        selected = self.controller.model.selected
        for index in self.stacking_order():
            x, y, box_width, box_height = geometry.rectangles[index]
            draft = drafts[index]
            enabled = draft.change.enabled
            is_selected = index == selected
            is_hovered = index == self.hover_index
            context.rectangle(x, y, box_width, box_height)
            if enabled:
                if is_selected:
                    fill_alpha = SELECTED_FILL_ALPHA
                elif is_hovered:
                    fill_alpha = HOVER_FILL_ALPHA
                else:
                    fill_alpha = DISPLAY_FILL_ALPHA
                context.set_source_rgba(*foreground, fill_alpha)
            else:
                context.set_source_rgba(*foreground, DISABLED_FILL_ALPHA)
            context.fill_preserve()
            if is_selected:
                context.set_source_rgba(*foreground, 1.0)
                context.set_line_width(2)
            elif not enabled:
                context.set_source_rgba(*foreground, DISABLED_STROKE_ALPHA)
                context.set_line_width(1.5)
                context.set_dash([4.0, 3.0])
            else:
                context.set_source_rgba(*foreground, 0.9 if is_hovered else NORMAL_STROKE_ALPHA)
                context.set_line_width(1.5 if is_hovered else 1)
            context.stroke()
            context.set_dash([])
            self._draw_label(
                context,
                draft.display.connector,
                x,
                y,
                box_width,
                box_height,
                foreground,
                1.0 if enabled else DISABLED_STROKE_ALPHA,
            )
        self._draw_guides(context, foreground, geometry.viewport, width, height)

    @Gtk.Template.Callback()
    def drag_begin(self, _: object, x: float, y: float) -> None:
        self.grab_focus()
        hit = self._hit_test(x, y)
        self.drag = Idle()
        if hit is None:
            return
        self.select_display(hit)
        draft = self.controller.model.drafts[hit]
        geometry = self.geometry(self.get_width(), self.get_height())
        self.drag = Dragging(
            hit,
            draft.key,
            (draft.change.x, draft.change.y),
            viewport_for_drag(geometry, draft, geometry.rectangles[hit]),
        )

    @Gtk.Template.Callback()
    def drag_update(self, _: object, dx: float, dy: float) -> None:
        drag = self.drag
        drafts = self.controller.model.drafts
        if not isinstance(drag, Dragging):
            return
        index = drag.index
        if not 0 <= index < len(drafts):
            self.drag = Idle()
            return
        if drafts[index].key != drag.key or self.controller.model.selected != index:
            self.drag = Idle()
            return
        factor = drag.viewport.factor
        position = snap_position(
            logical_rectangles(drafts),
            index,
            math.floor(drag.origin[0] + dx / factor),
            math.floor(drag.origin[1] + dy / factor),
            SNAP_DISTANCE / factor,
        )
        state = self.controller.move_selected(*position)
        self.changed(state)

    @Gtk.Template.Callback()
    def drag_end(self, *_: object) -> None:
        self.drag = Idle()
        self.queue_draw()

    @Gtk.Template.Callback()
    def pointer_moved(self, _: object, x: float, y: float) -> None:
        hovered = self._hit_test(x, y)
        if hovered != self.hover_index:
            self.hover_index = hovered
            self.queue_draw()

    @Gtk.Template.Callback()
    def pointer_left(self, *_: object) -> None:
        if self.hover_index is not None:
            self.hover_index = None
            self.queue_draw()

    @Gtk.Template.Callback()
    def key_pressed(self, _: object, keyval: int, _keycode: int, _state: Gdk.ModifierType) -> bool:
        move = KEY_MOVES.get(keyval)
        if move is None:
            return False
        state = self.controller.model.state
        draft = selected_draft(state)
        if draft is None:
            return False
        state = self.controller.move_selected(draft.change.x + move[0], draft.change.y + move[1])
        self.changed(state)
        return True

    def describe_selection(self, state: EditorState) -> None:
        draft = selected_draft(state)
        if draft is None:
            label = "Display arrangement"
        else:
            label = (
                f"Display arrangement. {draft.display.connector} selected at "
                f"{draft.change.x}, {draft.change.y}"
            )
        self.update_property([Gtk.AccessibleProperty.LABEL], [label])
