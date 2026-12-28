from types import SimpleNamespace
from typing import cast

from gui.window import Failure, Success, Window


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
