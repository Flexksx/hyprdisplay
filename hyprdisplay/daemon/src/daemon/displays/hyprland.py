import json
import logging
import re
import subprocess
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
    DisplaySetup,
    Position,
    RefreshRate,
    Rotation,
)


class HyprlandMonitor(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")

    name: str
    available_modes: list[str] = Field(alias="availableModes")
    make: str
    model: str
    serial: str
    width: int
    height: int
    refresh_rate: float = Field(alias="refreshRate")
    x: int
    y: int
    scale: float
    transform: Literal[0, 1, 2, 3]
    disabled: bool = False

    @staticmethod
    def to_domain(monitor: HyprlandMonitor) -> Display:
        modes = tuple(parse_mode(mode) for mode in monitor.available_modes)
        invalid_size = monitor.width <= 0 or monitor.height <= 0
        missing_mode = monitor.refresh_rate <= 0 or invalid_size
        if monitor.disabled and missing_mode:
            if not modes:
                raise ValueError(f"Disabled monitor has no available modes: {monitor.name}")
            current = modes[0]
        else:
            current = DisplayMode(
                width=DisplayDimensionSize(monitor.width),
                height=DisplayDimensionSize(monitor.height),
                refresh_rate=RefreshRate(monitor.refresh_rate),
            )
        current = next(
            (
                mode
                for mode in modes
                if mode.resolution == current.resolution
                and f"{mode.refresh_rate.hertz:.2f}" == f"{current.refresh_rate.hertz:.2f}"
            ),
            current,
        )
        if current not in modes:
            modes = (*modes, current)
        return Display(
            connector=monitor.name,
            available_modes=modes,
            key=DisplayKey(make=monitor.make, model=monitor.model, serial=monitor.serial),
            settings=DisplaySettings(
                mode=current,
                position=Position(x=monitor.x, y=monitor.y),
                scale=DisplayScale(monitor.scale if monitor.scale > 0 else 1),
                rotation=ROTATIONS[monitor.transform],
                enabled=not monitor.disabled,
            ),
        )


ROTATIONS = (Rotation.NORMAL, Rotation.CLOCKWISE_270, Rotation.CLOCKWISE_180, Rotation.CLOCKWISE_90)


def read_display_setup(executable: str) -> DisplaySetup:
    result = subprocess.run(
        [executable, "-j", "monitors", "all"], check=True, capture_output=True, text=True
    )
    monitors = TypeAdapter(list[HyprlandMonitor]).validate_json(result.stdout)
    return DisplaySetup(map(HyprlandMonitor.to_domain, monitors))


def parse_mode(value: str) -> DisplayMode:
    match = re.fullmatch(r"(\d+)x(\d+)@([\d.]+)Hz", value)
    if match is None:
        raise ValueError(f"Invalid display mode: {value}")
    return DisplayMode(
        DisplayDimensionSize(int(match[1])),
        DisplayDimensionSize(int(match[2])),
        RefreshRate(float(match[3])),
    )


def apply_event_layout(displays: tuple[Display, ...], *, executable: str) -> None:
    try:
        apply_displays(displays, executable=executable)
    except subprocess.CalledProcessError, RuntimeError:
        before = {display.connector for display in displays}
        after = {display.connector for display in read_display_setup(executable).displays}
        if before == after:
            raise
        logging.info("Monitors changed while applying a layout; processing the next event")


def apply_displays(displays: tuple[Display, ...], *, executable: str) -> None:
    probe = subprocess.run(
        [executable, "eval", "return 1"], check=False, capture_output=True, text=True
    )
    monitor_arguments = (
        _lua_monitor_arguments
        if probe.returncode == 0 and probe.stdout.strip() == "ok"
        else _keyword_monitor_arguments
    )
    for display in sorted(displays, key=lambda item: not item.settings.enabled):
        result = subprocess.run(
            [executable, *monitor_arguments(display)], check=True, capture_output=True, text=True
        )
        response = result.stdout.strip()
        if response != "ok":
            raise RuntimeError(f"Hyprland rejected {display.connector}: {response}")


def _lua_monitor_arguments(display: Display) -> tuple[str, ...]:
    output = json.dumps(display.connector)
    settings = display.settings
    if not settings.enabled:
        return "eval", f"hl.monitor({{ output = {output}, disabled = true }})"

    mode = json.dumps(_mode_argument(settings.mode))
    position = json.dumps(_position_argument(settings.position))
    rotation = ROTATIONS.index(settings.rotation)
    expression = (
        f"hl.monitor({{ output = {output}, mode = {mode}, position = {position}, "
        f"scale = {settings.scale.value}, transform = {rotation} }})"
    )
    return "eval", expression


def _keyword_monitor_arguments(display: Display) -> tuple[str, ...]:
    settings = display.settings
    if not settings.enabled:
        return "keyword", "monitor", f"{display.connector},disable"

    mode = _mode_argument(settings.mode)
    position = _position_argument(settings.position)
    rotation = ROTATIONS.index(settings.rotation)
    rule = f"{display.connector},{mode},{position},{settings.scale.value},transform,{rotation}"
    return "keyword", "monitor", rule


def _mode_argument(mode: DisplayMode) -> str:
    return f"{mode.width.value}x{mode.height.value}@{mode.refresh_rate.hertz}"


def _position_argument(position: Position) -> str:
    return f"{position.x}x{position.y}"
