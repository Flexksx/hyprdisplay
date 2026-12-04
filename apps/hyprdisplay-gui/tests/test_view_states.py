from types import SimpleNamespace
from typing import cast

from hyprdisplay_gui.layout_settings.view import LayoutSettingsView, NoLayouts, SavedLayouts
from hyprdisplay_gui.window import Failure, Success, Window


def test_empty_error_is_failure() -> None:
    messages = []
    window = cast(Window, SimpleNamespace(message=SimpleNamespace(set_text=messages.append)))

    def fail() -> None:
        raise ValueError

    result = Window.execute(window, fail)
    assert isinstance(result, Failure)
    assert messages == ["ValueError"]


def test_empty_success_is_success() -> None:
    messages = []
    window = cast(Window, SimpleNamespace(message=SimpleNamespace(set_text=messages.append)))
    result = Window.execute(window, lambda: None)
    assert isinstance(result, Success)
    assert result.value is None
    assert messages == [""]


def test_saved_layout_placeholder_is_not_a_layout() -> None:
    view = SimpleNamespace(
        layout_state=NoLayouts(), layouts=SimpleNamespace(get_selected=lambda: 0)
    )
    used = []
    LayoutSettingsView.use_selected(cast(LayoutSettingsView, view), used.append)
    assert used == []


def test_selected_saved_layout_is_used() -> None:
    view = SimpleNamespace(
        layout_state=SavedLayouts(("Desk", "Work")), layouts=SimpleNamespace(get_selected=lambda: 1)
    )
    used = []
    LayoutSettingsView.use_selected(cast(LayoutSettingsView, view), used.append)
    assert used == ["Work"]
