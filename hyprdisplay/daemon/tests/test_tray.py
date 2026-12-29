import asyncio
import subprocess
from pathlib import Path
from shutil import which

import pytest
from dbus_fast import Message, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.constants import MessageType

from core_model.display import Display, DisplaySet, display_set_from_displays
from core_model.layout import CustomLayoutKey, DefaultLayoutKey, LayoutKey
from daemon.tray import ITEM_PATH, MENU_PATH, WATCHER, LayoutChoices, publish


def _dbus_session_config(executable: str) -> Path | None:
    for candidate in (
        Path(executable).resolve().parent.parent / "share/dbus-1/session.conf",
        Path("/etc/dbus-1/session.conf"),
    ):
        if candidate.is_file():
            return candidate
    return None


def test_tray_publishes_default_before_named_layouts_and_applies_clicked_layout(
    display: Display, monkeypatch: pytest.MonkeyPatch
) -> None:
    executable = which("dbus-daemon")
    if executable is None:
        pytest.skip("Tray test requires a private D-Bus session")
    config = _dbus_session_config(executable)
    command = [executable, "--nofork", "--address=unix:tmpdir=/tmp", "--print-address=1"]
    command += ["--config-file", str(config)] if config is not None else ["--session"]
    with subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        text=True,
    ) as daemon:
        try:
            assert daemon.stdout is not None
            address = daemon.stdout.readline().strip()
            assert address
            monkeypatch.setenv("DBUS_SESSION_BUS_ADDRESS", address)
            asyncio.run(_exercise_tray(display_set_from_displays((display,))))
        finally:
            daemon.terminate()
            daemon.wait(timeout=5)


async def _exercise_tray(displays: DisplaySet) -> None:
    applied: list[tuple[LayoutKey, DisplaySet]] = []
    opened: list[bool] = []
    layouts = LayoutChoices(displays, ("Gaming", "Work"), None)

    def activate(key: LayoutKey, expected: DisplaySet) -> None:
        applied.append((key, expected))

    def open_gui() -> None:
        opened.append(True)

    watcher = await MessageBus().connect()
    registered = asyncio.Future[str]()

    def register(message: Message) -> Message | None:
        if message.interface != WATCHER or message.member != "RegisterStatusNotifierItem":
            return None
        assert message.body == [ITEM_PATH]
        assert message.sender is not None
        if not registered.done():
            registered.set_result(message.sender)
        return Message.new_method_return(message)

    watcher.add_message_handler(register)
    await watcher.request_name(WATCHER)
    tray = asyncio.create_task(publish(lambda: layouts, activate, open_gui))
    try:
        destination = await asyncio.wait_for(registered, timeout=5)
        icon = await watcher.call(
            Message(
                destination=destination,
                path=ITEM_PATH,
                interface="org.freedesktop.DBus.Properties",
                member="Get",
                signature="ss",
                body=["org.kde.StatusNotifierItem", "IconName"],
            )
        )
        assert icon is not None
        assert icon.message_type == MessageType.METHOD_RETURN, icon.body
        assert icon.body == [Variant("s", "hyprdisplay")]
        model = await watcher.call(
            Message(
                destination=destination,
                path=MENU_PATH,
                interface="com.canonical.dbusmenu",
                member="GetLayout",
                signature="iias",
                body=[0, -1, ["label"]],
            )
        )
        assert model is not None
        assert model.message_type == MessageType.METHOD_RETURN, model.body
        children = model.body[1][2]
        assert [child.value[1]["label"].value for child in children] == [
            "Open GUI",
            "Restore default layout",
            "Gaming",
            "Work",
        ]

        open_gui_item = children[0]
        response = await watcher.call(
            Message(
                destination=destination,
                path=MENU_PATH,
                interface="com.canonical.dbusmenu",
                member="Event",
                signature="isvu",
                body=[open_gui_item.value[0], "clicked", Variant("i", 0), 0],
            )
        )
        assert response is not None
        assert response.message_type == MessageType.METHOD_RETURN, response.body
        assert opened == [True]

        for child in children[1:3]:
            response = await watcher.call(
                Message(
                    destination=destination,
                    path=MENU_PATH,
                    interface="com.canonical.dbusmenu",
                    member="Event",
                    signature="isvu",
                    body=[child.value[0], "clicked", Variant("i", 0), 0],
                )
            )
            assert response is not None
            assert response.message_type == MessageType.METHOD_RETURN, response.body

        assert applied == [(DefaultLayoutKey.KEY, displays), (CustomLayoutKey("Gaming"), displays)]
    finally:
        tray.cancel()
        await asyncio.gather(tray, return_exceptions=True)
        watcher.disconnect()
