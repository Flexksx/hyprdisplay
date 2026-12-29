from types import SimpleNamespace
from typing import cast

import pytest

from gui.layout_settings.controller import RequestError
from gui.window import Window


def test_execute_returns_operation_result_without_touching_message() -> None:
    messages: list[str] = []
    window = cast(Window, SimpleNamespace(message=SimpleNamespace(set_text=messages.append)))

    result = Window.execute(window, lambda: 42)

    assert result == 42
    assert messages == []


@pytest.mark.parametrize(
    ("error", "expected_message"),
    [
        (RequestError("daemon unavailable"), "daemon unavailable"),
        (OSError("socket closed"), "socket closed"),
        (ValueError(), "ValueError"),
    ],
)
def test_execute_reports_system_errors_on_message_label(
    error: Exception, expected_message: str
) -> None:
    messages: list[str] = []
    window = cast(Window, SimpleNamespace(message=SimpleNamespace(set_text=messages.append)))

    def fail() -> None:
        raise error

    result = Window.execute(window, fail)

    assert result is None
    assert messages == [expected_message]


def test_execute_reports_to_explicit_status_label() -> None:
    main_messages: list[str] = []
    status_messages: list[str] = []
    window = cast(
        Window,
        SimpleNamespace(
            message=SimpleNamespace(set_text=main_messages.append),
        ),
    )
    status = SimpleNamespace(set_text=status_messages.append)

    def fail() -> None:
        raise RequestError("cannot save")

    result = Window.execute(window, fail, status=status)

    assert result is None
    assert main_messages == []
    assert status_messages == ["cannot save"]
