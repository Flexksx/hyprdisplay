import logging
import socket
import threading
from subprocess import CalledProcessError
from typing import assert_never

from core_model.display import UnsupportedDisplayMode
from core_model.layout import ConnectedDisplaysChanged, KeepCurrentSetup
from daemon.displays import hyprland
from daemon.layouts import service as layouts
from daemon.layouts.service import ProfileSession
from daemon.settings import Settings

LOGGER: logging.Logger = logging.getLogger(__name__)


def listen(
    connection: socket.socket,
    lock: threading.RLock,
    settings: Settings,
    session: ProfileSession,
) -> None:
    with connection.makefile(encoding="utf-8") as stream:
        for line in stream:
            event = hyprland.parse_monitor_event(line)
            if event is None:
                continue
            if isinstance(event, hyprland.MalformedMonitorEvent):
                LOGGER.warning("Ignoring malformed Hyprland monitor event: %s", event.name)
                continue

            _reconcile_event(event, lock, settings, session)


def _reconcile_event(
    event: hyprland.MonitorEvent,
    lock: threading.RLock,
    settings: Settings,
    session: ProfileSession,
) -> None:
    try:
        with lock:
            outcome: layouts.MonitorEventOutcome = layouts.handle_display_setup_change(
                event, session=session, hyprctl=settings.hyprctl, layout_path=settings.layout_path
            )
    except OSError, ValueError, CalledProcessError, hyprland.MonitorRuleRejectedError:
        LOGGER.exception("Could not reconcile Hyprland monitor event %r", event)
        return

    match outcome:
        case KeepCurrentSetup() | hyprland.MonitorRulesAcknowledged():
            return
        case layouts.SupersededMonitorEvent():
            LOGGER.debug("Monitor event no longer matches the live setup: %r", event)
        case hyprland.TopologyChangedDuringApply() | ConnectedDisplaysChanged():
            LOGGER.info("Monitors changed while restoring a layout")
        case UnsupportedDisplayMode(connector):
            LOGGER.warning("Cannot restore the layout: invalid mode for %s", connector)
        case _:
            assert_never(outcome)
