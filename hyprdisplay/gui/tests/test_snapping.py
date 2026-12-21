import pytest

from hyprdisplay_gui.outputs_canvas.snapping import snap_position


@pytest.mark.parametrize(
    ("x", "y", "expected"),
    [
        (990, 7, (1000, 0)),
        (-795, 4, (-800, 0)),
        (6, 990, (0, 1000)),
        (4, -595, (0, -600)),
        (1300, 300, (1300, 300)),
        (990, 2000, (990, 2000)),
    ],
)
def test_snap_to_neighbor_edges_and_alignments(x: int, y: int, expected: tuple[int, int]) -> None:
    rectangles = [(0, 0, 1000, 1000), (0, 0, 800, 600)]
    assert snap_position(rectangles, 1, x, y, 12) == expected


def test_snap_uses_nearest_monitor_edge() -> None:
    rectangles = [(0, 0, 1000, 1000), (1805, 0, 1000, 1000), (0, 0, 800, 600)]
    assert snap_position(rectangles, 2, 1003, 400, 12) == (1005, 400)


def test_single_monitor_does_not_snap() -> None:
    assert snap_position([(0, 0, 800, 600)], 0, -23, 47, 12) == (-23, 47)
