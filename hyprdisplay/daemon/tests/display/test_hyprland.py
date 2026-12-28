import json
import subprocess

import pytest

from core_model.display import Display, DisplaySetup
from daemon.displays import hyprland
from daemon.displays.hyprland import apply_displays, read_display_setup


def test_read_display_setup_rejects_duplicate_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monitor = {
        "name": "DP-1",
        "availableModes": ["1920x1080@60Hz"],
        "make": "Acme",
        "model": "Panel",
        "serial": "",
        "width": 1920,
        "height": 1080,
        "refreshRate": 60.0,
        "x": 0,
        "y": 0,
        "scale": 1.0,
        "transform": 0,
    }
    monitors = [monitor, {**monitor, "name": "DP-2"}]

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, json.dumps(monitors), "")

    monkeypatch.setattr(subprocess, "run", run)

    with pytest.raises(ValueError, match="Duplicate display key for DP-1 and DP-2"):
        read_display_setup("hyprctl")


def test_lua_configuration_applies_monitors_and_checks_response(
    display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    observed = DisplaySetup((display.disable(), other_display))
    monkeypatch.setattr(hyprland, "read_display_setup", lambda _executable: observed)
    apply_displays((display.disable(), other_display), executable="hyprctl")
    assert calls[0][1:] == ["eval", "return 1"]
    assert 'output = "second", disabled = false' in calls[1][2]
    assert 'output = "first", disabled = true' in calls[2][2]

    def rejected(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        output = "ok" if args[-1] == "return 1" else "invalid monitor rule"
        return subprocess.CompletedProcess(args, 0, output, "")

    monkeypatch.setattr(subprocess, "run", rejected)
    with pytest.raises(RuntimeError, match="invalid monitor rule"):
        apply_displays((display,), executable="hyprctl")


def test_apply_warns_when_hyprland_acknowledges_but_leaves_monitor_disabled(
    display: Display, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(
        hyprland, "read_display_setup", lambda _executable: DisplaySetup((display.disable(),))
    )

    apply_displays((display,), executable="hyprctl")

    assert f"{display.connector}: requested enabled, Hyprland reports disabled" in caplog.text
