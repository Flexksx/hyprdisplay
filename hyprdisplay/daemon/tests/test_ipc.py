from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from core_model.display import Display
from core_model.layout import CustomLayoutKey, capture_layout
from daemon.ipc.server import dispatch
from daemon.layouts.files import read_named_layouts, write_named_layouts
from daemon.layouts.service import LayoutSession
from protocol import REQUEST, Failure, FailureCode


def test_delayed_delete_does_not_remove_same_name_from_new_setup(
    display: Display,
    other_display: Display,
    tmp_path: Path,
    record_display_changes: Callable[[tuple[Display, ...]], list[tuple[Display, ...]]],
) -> None:
    record_display_changes((other_display,))
    key = CustomLayoutKey("Work")
    saved = [capture_layout(key, (display,)), capture_layout(key, (other_display,))]
    named_path = tmp_path / "named-layouts.json"
    write_named_layouts(named_path, saved)
    response = dispatch(
        REQUEST.validate_python(
            {"action": "delete", "name": "Work", "keys": [asdict(display.key)]}
        ),
        session=LayoutSession(),
        hyprctl="hyprctl",
        layout_path=tmp_path / "layouts.json",
    )

    assert isinstance(response, Failure)
    assert response.code == FailureCode.CONNECTED_DISPLAYS_CHANGED
    assert response.model_dump() == {
        "code": FailureCode.CONNECTED_DISPLAYS_CHANGED,
        "error": "Connected displays have changed; refresh and try again",
    }
    assert read_named_layouts(named_path) == saved
