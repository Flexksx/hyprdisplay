import json
import subprocess
from dataclasses import replace
from unittest.mock import Mock

import pytest

from core_model.display import (
    Display,
    DisplayModes,
    DisplaySetup,
    NoDisplayModes,
    RefreshRate,
    disable_display,
)
from daemon.displays import hyprland
from daemon.displays.hyprland import apply_displays, read_display_setup


@pytest.mark.parametrize("refresh_rate", [59.999, 59.9991])
def test_read_display_setup_matches_the_closest_available_refresh_rate(
    refresh_rate: float, monkeypatch: pytest.MonkeyPatch
) -> None:
    monitors = [
        {
            "name": "DP-1",
            "availableModes": ["1920x1080@60.00Hz", "1920x1080@59.999Hz"],
            "make": "Acme",
            "model": "Panel",
            "serial": "one",
            "width": 1920,
            "height": 1080,
            "refreshRate": refresh_rate,
            "x": 0,
            "y": 0,
            "scale": 1.0,
            "transform": 0,
        }
    ]

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(args, 0, json.dumps(monitors), "")

    monkeypatch.setattr(subprocess, "run", run)

    setup = read_display_setup("hyprctl")

    assert next(iter(setup.values())).settings.mode.refresh_rate == RefreshRate(59.999)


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


@pytest.fixture
def monitor() -> hyprland.HyprlandMonitor:
    return hyprland.HyprlandMonitor(
        name="DP-1",
        availableModes=[],
        make="Acme",
        model="Panel",
        serial="one",
        width=1920,
        height=1080,
        refreshRate=60,
        x=0,
        y=0,
        scale=1,
        transform=0,
    )


def test_monitor_without_advertised_modes_keeps_its_current_settings(
    monitor: hyprland.HyprlandMonitor,
) -> None:
    display = monitor.to_domain()

    assert display.available_modes == NoDisplayModes()
    assert display.settings.mode == hyprland.parse_mode("1920x1080@60Hz")


def test_monitor_keeps_advertised_modes_in_hyprland_order(
    monitor: hyprland.HyprlandMonitor,
) -> None:
    smaller = "1280x720@60Hz"
    larger = "2560x1440@60Hz"
    reported = monitor.model_copy(update={"available_modes": [smaller, larger]})

    display = reported.to_domain()

    assert display.available_modes == DisplayModes(
        (hyprland.parse_mode(smaller), hyprland.parse_mode(larger))
    )
    assert display.settings.mode == hyprland.parse_mode("1920x1080@60Hz")


@pytest.mark.parametrize("missing_field", ["width", "height", "refresh_rate"])
def test_disabled_monitor_without_a_current_mode_uses_first_advertised_mode(
    monitor: hyprland.HyprlandMonitor, missing_field: str
) -> None:
    disabled = monitor.model_copy(
        update={
            "disabled": True,
            missing_field: 0,
            "available_modes": ["1920x1080@60Hz", "2560x1440@60Hz"],
        }
    )

    display = disabled.to_domain()

    assert not display.settings.enabled
    assert display.settings.mode == hyprland.parse_mode("1920x1080@60Hz")


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("width", "Display dimension must be non-negative"),
        ("refresh_rate", "Refresh rate must be finite and positive"),
        ("scale", "Scale must be finite and positive"),
    ],
)
def test_monitor_rejects_negative_mode_or_scale_values(
    monitor: hyprland.HyprlandMonitor, field: str, message: str
) -> None:
    invalid = monitor.model_copy(
        update={"disabled": True, "available_modes": ["1920x1080@60Hz"], field: -1}
    )

    with pytest.raises(ValueError, match=message):
        invalid.to_domain()


def test_lua_configuration_applies_monitors_and_checks_response(
    display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = []

    def run(args: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "ok\n", "")

    monkeypatch.setattr(subprocess, "run", run)
    observed = DisplaySetup((disable_display(display), other_display))
    monkeypatch.setattr(hyprland, "read_display_setup", lambda _executable: observed)
    apply_displays((disable_display(display), other_display), executable="hyprctl")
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
        hyprland,
        "read_display_setup",
        lambda _executable: DisplaySetup((disable_display(display),)),
    )

    apply_displays((display,), executable="hyprctl")

    assert f"{display.connector}: requested enabled, Hyprland reports disabled" in caplog.text


def test_event_apply_detects_replacement_on_same_connector(
    display: Display, other_display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    replacement: Display = replace(other_display, connector=display.connector)
    monkeypatch.setattr(
        hyprland, "apply_displays", Mock(side_effect=hyprland.MonitorRuleRejectedError("rejected"))
    )
    monkeypatch.setattr(
        hyprland, "read_display_setup", Mock(return_value=DisplaySetup((replacement,)))
    )

    assert hyprland.apply_event_layout((display,), executable="hyprctl") == (
        hyprland.TopologyChangedDuringApply()
    )
