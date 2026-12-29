from collections.abc import Callable
from typing import cast

from pydantic import BaseModel

from core_model import DisplayScale, Rotation
from core_model.display import (
    Display,
    DisplayDimensionSize,
    DisplayKey,
    DisplayMode,
    DisplayModes,
    DisplaySettings,
    NoDisplayModes,
    Position,
    RefreshRate,
    Resolution,
)
from protocol import (
    DisplayState,
    Failure,
    LayoutState,
    Request,
    StateReply,
)

DEFAULT_MODE = DisplayMode(
    Resolution(DisplayDimensionSize(1920), DisplayDimensionSize(1080)), RefreshRate(60)
)


def mode(width: int, height: int, hertz: float) -> DisplayMode:
    return DisplayMode(
        Resolution(DisplayDimensionSize(width), DisplayDimensionSize(height)), RefreshRate(hertz)
    )


def display(
    connector: str,
    *,
    modes: tuple[DisplayMode, ...] = (DEFAULT_MODE,),
    live_mode: DisplayMode | None = None,
    x: int = 0,
    y: int = 0,
    scale: float = 1.0,
    rotation: Rotation = Rotation.NORMAL,
    enabled: bool = True,
) -> Display:
    if live_mode is not None:
        live = live_mode
    elif modes:
        live = modes[0]
    else:
        live = DEFAULT_MODE
    return Display(
        key=DisplayKey("Acme", "Panel", connector),
        settings=DisplaySettings(
            live, Position(x, y), DisplayScale(scale), rotation, enabled=enabled
        ),
        available_modes=_modes(modes),
        connector=connector,
    )


def _modes(modes: tuple[DisplayMode, ...]) -> DisplayModes | NoDisplayModes:
    if not modes:
        return NoDisplayModes()
    return DisplayModes((modes[0], *modes[1:]))


def state_reply(
    displays: tuple[Display, ...],
    *,
    layouts: tuple[str, ...] = (),
    active: str | None = None,
) -> StateReply:
    return StateReply(
        result=LayoutState(
            displays=[DisplayState.from_display(display) for display in displays],
            layouts=layouts,
            active_layout=active,
        )
    )


class FakeSender:
    def __init__(self, handler: Callable[[Request], BaseModel]) -> None:
        self.handler = handler
        self.messages: list[Request] = []

    def __call__[Reply: BaseModel](
        self, message: Request, *, reply_type: type[Reply]
    ) -> Reply | Failure:
        self.messages.append(message)
        return cast(Reply | Failure, self.handler(message))
