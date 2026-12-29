import pytest
from helpers import display

from core_model import Rotation
from gui.layout_editor import draft_from_display
from gui.outputs_canvas.geometry import (
    CANVAS_MARGIN,
    Viewport,
    display_extent,
    layout_geometry,
    logical_rectangles,
    snap_guides,
    viewport_for_drag,
)


@pytest.mark.parametrize(
    ("rotation", "expected"),
    [
        (Rotation.NORMAL, (960.0, 540.0)),
        (Rotation.CLOCKWISE_90, (540.0, 960.0)),
        (Rotation.CLOCKWISE_180, (960.0, 540.0)),
        (Rotation.CLOCKWISE_270, (540.0, 960.0)),
    ],
)
def test_display_extent_applies_rotation_and_scale(
    rotation: Rotation, expected: tuple[float, float]
) -> None:
    draft = draft_from_display(display("DP-1", scale=2.0, rotation=rotation))

    assert display_extent(draft) == expected


def test_logical_rectangles_report_positions_and_scaled_sizes() -> None:
    drafts = (
        draft_from_display(display("DP-1", x=10, y=-20, scale=2.0)),
        draft_from_display(display("DP-2", x=1920, y=0)),
    )

    assert logical_rectangles(drafts) == (
        (10, -20, 960.0, 540.0),
        (1920, 0, 1920.0, 1080.0),
    )


def test_layout_geometry_fits_displays_between_canvas_margins() -> None:
    drafts = (
        draft_from_display(display("DP-1")),
        draft_from_display(display("DP-2", x=1920)),
    )

    geometry = layout_geometry(drafts, 800, 600)

    factor = (800 - 2 * CANVAS_MARGIN) / 3840
    assert geometry.viewport == Viewport(0, 0, factor)
    expected = (
        (CANVAS_MARGIN, CANVAS_MARGIN, 1920 * factor, 1080 * factor),
        (CANVAS_MARGIN + 1920 * factor, CANVAS_MARGIN, 1920 * factor, 1080 * factor),
    )
    assert geometry.rectangles[0] == pytest.approx(expected[0])
    assert geometry.rectangles[1] == pytest.approx(expected[1])


def test_layout_geometry_with_viewport_freezes_display_mapping() -> None:
    drafts = (
        draft_from_display(display("DP-1")),
        draft_from_display(display("DP-2", x=1920)),
    )

    geometry = layout_geometry(drafts, 800, 600, viewport=Viewport(0, 0, 0.5))

    assert geometry.rectangles == (
        (CANVAS_MARGIN, CANVAS_MARGIN, 960.0, 540.0),
        (CANVAS_MARGIN + 960.0, CANVAS_MARGIN, 960.0, 540.0),
    )


def test_viewport_for_drag_keeps_display_rectangle_fixed() -> None:
    draft = draft_from_display(display("DP-1", x=100, y=50))
    geometry = layout_geometry((draft,), 800, 600)
    viewport = viewport_for_drag(geometry, draft, geometry.rectangles[0])

    redrawn = layout_geometry((draft,), 800, 600, viewport=viewport)

    assert redrawn.rectangles[0] == pytest.approx(geometry.rectangles[0])


def test_snap_guides_report_shared_edges_with_other_displays() -> None:
    rectangles = ((0.0, 0.0, 100.0, 100.0), (100.0, 20.0, 100.0, 100.0))

    guides = snap_guides(rectangles, 0)

    assert guides.vertical == (100.0,)
    assert guides.horizontal == ()
