from collections.abc import Sequence

Rect = tuple[float, float, float, float]


def snap_position(
    rectangles: Sequence[Rect], index: int, x: int, y: int, threshold: float
) -> tuple[int, int]:
    _, _, width, height = rectangles[index]
    others = [rect for i, rect in enumerate(rectangles) if i != index]
    horizontal = [
        edge
        for left, top, other_width, other_height in others
        if y <= top + other_height + threshold and y + height >= top - threshold
        for edge in (left - width, left + other_width)
    ]
    vertical = [
        edge
        for left, top, other_width, other_height in others
        if x <= left + other_width + threshold and x + width >= left - threshold
        for edge in (top - height, top + other_height)
    ]
    x = nearest(x, horizontal, threshold)
    y = nearest(y, vertical, threshold)
    aligned_y = [
        edge
        for left, top, other_width, other_height in others
        if min(abs(x + width - left), abs(x - left - other_width)) <= threshold
        for edge in (top, top + other_height - height)
    ]
    aligned_x = [
        edge
        for left, top, other_width, other_height in others
        if min(abs(y + height - top), abs(y - top - other_height)) <= threshold
        for edge in (left, left + other_width - width)
    ]
    return nearest(x, aligned_x, threshold), nearest(y, aligned_y, threshold)


def nearest(position: int, candidates: list[float], threshold: float) -> int:
    if not candidates:
        return position
    candidate = min(candidates, key=lambda value: abs(value - position))
    return round(candidate) if abs(candidate - position) <= threshold else position
