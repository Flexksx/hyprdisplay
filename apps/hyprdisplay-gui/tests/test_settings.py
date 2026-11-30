from pathlib import Path

import pytest

from hyprdisplay_gui.settings import Settings


def test_socket_and_timeout_can_be_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HYPRDISPLAY_IPC_SOCKET", "/tmp/custom-hyprdisplay.sock")
    monkeypatch.setenv("HYPRDISPLAY_GUI_TIMEOUT", "2.5")
    settings = Settings()
    assert settings.ipc_socket == Path("/tmp/custom-hyprdisplay.sock")
    assert settings.gui_timeout == 2.5


def test_socket_defaults_to_runtime_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HYPRDISPLAY_IPC_SOCKET", raising=False)
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/tmp/user-runtime")
    assert Settings().ipc_socket == Path("/tmp/user-runtime/hyprdisplay.sock")
