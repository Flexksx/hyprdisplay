from io import StringIO
from pathlib import Path
from threading import RLock
from unittest.mock import Mock

import pytest

from core_model.display import DisplaySetup
from daemon import hyprland_events
from daemon.displays import hyprland
from daemon.layouts.service import ProfileSession
from daemon.settings import Settings


def test_listener_continues_after_a_failed_snapshot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    connection: Mock = Mock()
    connection.makefile.return_value = StringIO("monitorremoved>>DP-1\nmonitorremoved>>DP-2\n")
    read_setup: Mock = Mock(side_effect=[OSError("read failed"), DisplaySetup(())])
    monkeypatch.setattr(hyprland, "read_display_setup", read_setup)
    settings: Settings = Settings(
        ipc_socket=tmp_path / "gui.sock", layout_path=tmp_path / "layouts.json"
    )

    hyprland_events.listen(connection, RLock(), settings, ProfileSession())

    assert read_setup.call_count == 2
