from collections.abc import Sequence
from dataclasses import dataclass

from core_model import Rotation
from gui.layout_editor import DisplayDraft

CANVAS_MARGIN = 20.0
Rect = tuple[float, float, float, float]


@dataclass(frozen=True, slots=True)
class Viewport:
    left: float
    top: float
    factor: float


@dataclass(frozen=True, slots=True)
class LayoutGeometry:
    rectangles: tuple[Rect, ...]
    viewport: Viewport


@dataclass(frozen=True, slots=True)
class SnapGuides:
    vertical: tuple[float, ...]
    horizontal: tuple[float, ...]


def display_extent(draft: DisplayDraft) -> tuple[float, float]:
    mode = draft.change.mode
    width = mode.resolution.width.value
    height = mode.resolution.height.value
    if draft.change.rotation in (Rotation.CLOCKWISE_90, Rotation.CLOCKWISE_270):
        width, height = height, width
    scale = draft.change.scale.value
    return width / scale, height / scale


def logical_rectangles(drafts: Sequence[DisplayDraft]) -> tuple[Rect, ...]:
    return tuple((draft.change.x, draft.change.y, *display_extent(draft)) for draft in drafts)


def layout_geometry(
    drafts: Sequence[DisplayDraft],
    width: int,
    height: int,
    *,
    viewport: Viewport | None = None,
) -> LayoutGeometry:
    if not drafts:
        return LayoutGeometry((), Viewport(0.0, 0.0, 1.0))
    sizes = tuple(display_extent(draft) for draft in drafts)
    if viewport is None:
        left = min(draft.change.x for draft in drafts)
        top = min(draft.change.y for draft in drafts)
        right = max(draft.change.x + size[0] for draft, size in zip(drafts, sizes, strict=True))
        bottom = max(draft.change.y + size[1] for draft, size in zip(drafts, sizes, strict=True))
        factor = float(
            max(
                0.001,
                min(
                    (width - 2 * CANVAS_MARGIN) / max(right - left, 1),
                    (height - 2 * CANVAS_MARGIN) / max(bottom - top, 1),
                ),
            )
        )
        viewport = Viewport(left, top, factor)
    rectangles = tuple(
        (
            CANVAS_MARGIN + (draft.change.x - viewport.left) * viewport.factor,
            CANVAS_MARGIN + (draft.change.y - viewport.top) * viewport.factor,
            size[0] * viewport.factor,
            size[1] * viewport.factor,
        )
        for draft, size in zip(drafts, sizes, strict=True)
    )
    return LayoutGeometry(rectangles, viewport)


def viewport_for_drag(geometry: LayoutGeometry, draft: DisplayDraft, rect: Rect) -> Viewport:
    factor = geometry.viewport.factor
    return Viewport(
        draft.change.x - (rect[0] - CANVAS_MARGIN) / factor,
        draft.change.y - (rect[1] - CANVAS_MARGIN) / factor,
        factor,
    )


def snap_guides(rectangles: Sequence[Rect], index: int) -> SnapGuides:
    left, top, width, height = rectangles[index]
    vertical: set[float] = set()
    horizontal: set[float] = set()
    for other_index, (other_left, other_top, other_width, other_height) in enumerate(rectangles):
        if other_index == index:
            continue
        for x in (other_left, other_left + other_width):
            if x in (left, left + width):
                vertical.add(x)
        for y in (other_top, other_top + other_height):
            if y in (top, top + height):
                horizontal.add(y)
    return SnapGuides(tuple(sorted(vertical)), tuple(sorted(horizontal)))
