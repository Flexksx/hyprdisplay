import subprocess
from dataclasses import replace

import pytest

from hyprdisplay_daemon.display.adapters import apply_displays
from hyprdisplay_daemon.display.domain import Display


def test_lua_configuration_applies_monitors_and_checks_response(
    display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HYPRDISPLAY_IPC_SOCKET", "/tmp/hyprdisplay-test.sock")
    calls = []

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    apply_displays((replace(display, enabled=False), other_display))
    assert calls[0][1:] == ["eval", "return 1"]
    assert 'output = "second"' in calls[1][2]
    assert 'output = "first", disabled = true' in calls[2][2]

    def rejected(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        output = "ok" if args[-1] == "return 1" else "invalid monitor rule"
        return subprocess.CompletedProcess(args, 0, output, "")

    monkeypatch.setattr(subprocess, "run", rejected)
    with pytest.raises(RuntimeError, match="invalid monitor rule"):
        apply_displays((display,))
