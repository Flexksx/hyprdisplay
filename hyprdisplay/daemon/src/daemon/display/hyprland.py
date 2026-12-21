import json
import logging
import re
import subprocess
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from core.display import (
    Display,
    DisplayDimensionSize,
    DisplayIdentity,
    DisplayMode,
    DisplayScale,
    DisplaySettings,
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


ROTATIONS = (Rotation.NORMAL, Rotation.CLOCKWISE_270, Rotation.CLOCKWISE_180, Rotation.CLOCKWISE_90)


def load_displays(executable: str) -> list[Display]:
    result = subprocess.run(
        [executable, "-j", "monitors", "all"], check=True, capture_output=True, text=True
    )
    monitors = TypeAdapter(list[HyprlandMonitor]).validate_json(result.stdout)
    return [display_from_monitor(monitor) for monitor in monitors]


def display_from_monitor(monitor: HyprlandMonitor) -> Display:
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
        enabled=not monitor.disabled,
        available_modes=modes,
        identity=DisplayIdentity(make=monitor.make, model=monitor.model, serial=monitor.serial),
        settings=DisplaySettings(
            mode=current,
            position=Position(x=monitor.x, y=monitor.y),
            scale=DisplayScale(monitor.scale if monitor.scale > 0 else 1),
            rotation=ROTATIONS[monitor.transform],
        ),
    )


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
        after = {display.connector for display in load_displays(executable)}
        if before == after:
            raise
        logging.info("Monitors changed while applying a layout; processing the next event")


def apply_displays(displays: tuple[Display, ...], *, executable: str) -> None:
    probe = subprocess.run(
        [executable, "eval", "return 1"], check=False, capture_output=True, text=True
    )
    lua = probe.returncode == 0 and probe.stdout.strip() == "ok"
    for display in sorted(displays, key=lambda item: not item.enabled):
        settings = display.settings
        mode = settings.mode
        resolution = f"{mode.width.value}x{mode.height.value}@{mode.refresh_rate.hertz}"
        position = f"{settings.position.x}x{settings.position.y}"
        if lua:
            output = json.dumps(display.connector)
            if display.enabled:
                expression = (
                    f"hl.monitor({{ output = {output}, mode = {json.dumps(resolution)}, "
                    f"position = {json.dumps(position)}, scale = {settings.scale.value}, "
                    f"transform = {ROTATIONS.index(settings.rotation)} }})"
                )
            else:
                expression = f"hl.monitor({{ output = {output}, disabled = true }})"
            arguments = [executable, "eval", expression]
        else:
            value = f"{display.connector},disable"
            if display.enabled:
                value = (
                    f"{display.connector},{resolution},{position},{settings.scale.value},"
                    f"transform,{ROTATIONS.index(settings.rotation)}"
                )
            arguments = [executable, "keyword", "monitor", value]
        result = subprocess.run(arguments, check=True, capture_output=True, text=True)
        if result.stdout.strip() != "ok":
            raise RuntimeError(f"Hyprland rejected {display.connector}: {result.stdout.strip()}")
