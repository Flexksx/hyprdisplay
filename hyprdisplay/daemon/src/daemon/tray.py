import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from subprocess import DEVNULL, CalledProcessError, Popen
from typing import Annotated

from dbus_fast import DBusError, Message, Variant
from dbus_fast.aio import MessageBus
from dbus_fast.annotations import (
    DBusBool,
    DBusInt32,
    DBusObjectPath,
    DBusSignature,
    DBusStr,
    DBusUInt32,
    DBusVariant,
)
from dbus_fast.constants import MessageFlag, MessageType, PropertyAccess
from dbus_fast.errors import InvalidAddressError
from dbus_fast.service import ServiceInterface, dbus_method, dbus_property, dbus_signal

from core_model.display import DisplaySet, display_set_from_displays
from core_model.layout import CustomLayoutKey, DefaultLayoutKey, LayoutKey
from daemon.layouts import service as layouts
from daemon.settings import Settings

WATCHER = "org.kde.StatusNotifierWatcher"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/Menu"
ROOT = 0
OPEN_GUI_ID = 1
FIRST_LAYOUT_ITEM_ID = 2
READ = PropertyAccess.READ
DBUS = "org.freedesktop.DBus"
DBUS_PATH = "/org/freedesktop/DBus"

MenuNode = Annotated[tuple[int, dict[str, Variant], list[Variant]], DBusSignature("(ia{sv}av)")]
MenuLayout = Annotated[tuple[int, MenuNode], DBusSignature("u(ia{sv}av)")]
ItemIds = Annotated[list[int], DBusSignature("ai")]
PropertyNames = Annotated[list[str], DBusSignature("as")]
MenuProperties = Annotated[list[tuple[int, dict[str, Variant]]], DBusSignature("a(ia{sv})")]
MenuEvents = Annotated[list[tuple[int, str, Variant, int]], DBusSignature("a(isvu)")]
MenuUpdates = Annotated[tuple[list[int], list[int]], DBusSignature("aiai")]
MenuRevision = Annotated[tuple[int, int], DBusSignature("ui")]


class StatusNotifierItem(ServiceInterface):
    def __init__(self) -> None:
        super().__init__("org.kde.StatusNotifierItem")

    @dbus_property(READ, name="Id")
    def item_id(self) -> DBusStr:
        return "hyprdisplay"

    @dbus_property(READ, name="Title")
    def title(self) -> DBusStr:
        return "Hyprdisplay"

    @dbus_property(READ, name="Category")
    def category(self) -> DBusStr:
        return "Hardware"

    @dbus_property(READ, name="Status")
    def status(self) -> DBusStr:
        return "Active"

    @dbus_property(READ, name="IconName")
    def icon_name(self) -> DBusStr:
        return "hyprdisplay"

    @dbus_property(READ, name="ItemIsMenu")
    def item_is_menu(self) -> DBusBool:
        return True

    @dbus_property(READ, name="Menu")
    def menu_path(self) -> DBusObjectPath:
        return MENU_PATH


@dataclass(frozen=True, slots=True)
class LayoutChoices:
    displays: DisplaySet
    names: tuple[str, ...]
    active: CustomLayoutKey | None


EMPTY_LAYOUTS = LayoutChoices(DisplaySet(frozenset()), (), None)


class LayoutMenu(ServiceInterface):
    def __init__(
        self,
        read_layouts: Callable[[], LayoutChoices],
        activate: Callable[[LayoutKey, DisplaySet], None],
        open_gui: Callable[[], None],
    ) -> None:
        super().__init__("com.canonical.dbusmenu")
        self.read_layouts = read_layouts
        self.activate = activate
        self.open_gui = open_gui
        self.layouts = EMPTY_LAYOUTS
        self.revision = 1
        self.items: dict[int, LayoutKey] = {FIRST_LAYOUT_ITEM_ID: DefaultLayoutKey.KEY}
        self.refresh_lock = asyncio.Lock()

    @dbus_property(READ, name="Version")
    def version(self) -> DBusUInt32:
        return 3

    @dbus_property(READ, name="TextDirection")
    def text_direction(self) -> DBusStr:
        return "ltr"

    @dbus_property(READ, name="Status")
    def status(self) -> DBusStr:
        return "normal"

    @dbus_signal(name="LayoutUpdated")
    def layout_updated(self, revision: int, parent: int) -> MenuRevision:
        return revision, parent

    async def refresh(self) -> bool:
        async with self.refresh_lock:
            try:
                layouts = await asyncio.to_thread(self.read_layouts)
            except (OSError, ValueError, CalledProcessError) as error:
                logging.warning("Cannot read tray layouts: %s", error)
                layouts = EMPTY_LAYOUTS
            if layouts == self.layouts:
                return False
            if (layouts.displays, layouts.names) != (self.layouts.displays, self.layouts.names):
                first_id = max(self.items) + 1
                keys: list[LayoutKey] = [DefaultLayoutKey.KEY]
                keys.extend(CustomLayoutKey(name) for name in layouts.names)
                self.items = dict(enumerate(keys, first_id))
            self.layouts = layouts
            self.revision += 1
            self.layout_updated(self.revision, ROOT)
            return True

    def _is_menu_item(self, item: int) -> bool:
        return item == OPEN_GUI_ID or item in self.items

    def properties_for(self, item: int, names: list[str]) -> dict[str, Variant]:
        if item == ROOT:
            properties = {"children-display": Variant("s", "submenu")}
        elif item == OPEN_GUI_ID:
            properties = {
                "label": Variant("s", "Open GUI"),
                "enabled": Variant("b", True),
            }
        else:
            key = self.items[item]
            default = isinstance(key, DefaultLayoutKey)
            active = self.layouts.active
            properties = {
                "label": Variant(
                    "s", "Restore default layout" if default else key.name.replace("_", "__")
                ),
                "enabled": Variant("b", bool(self.layouts.displays)),
                "toggle-type": Variant("s", "radio"),
                "toggle-state": Variant("i", int(key == (active or DefaultLayoutKey.KEY))),
            }
        return {name: value for name, value in properties.items() if not names or name in names}

    @dbus_method(name="GetLayout")
    async def get_layout(
        self, parent: DBusInt32, depth: DBusInt32, names: PropertyNames
    ) -> MenuLayout:
        if parent == ROOT:
            await self.refresh()
        elif parent != OPEN_GUI_ID and parent not in self.items:
            raise DBusError("com.canonical.dbusmenu.Error.InvalidMenuItem", "Unknown menu item")
        children: list[Variant] = []
        if parent == ROOT and depth != 0:
            children = [
                Variant("(ia{sv}av)", (item, self.properties_for(item, names), []))
                for item in [OPEN_GUI_ID, *self.items]
            ]
        return self.revision, (parent, self.properties_for(parent, names), children)

    @dbus_method(name="GetGroupProperties")
    def get_group_properties(self, items: ItemIds, names: PropertyNames) -> MenuProperties:
        return [
            (item, self.properties_for(item, names))
            for item in items or [OPEN_GUI_ID, *self.items]
            if item == ROOT or self._is_menu_item(item)
        ]

    @dbus_method(name="GetProperty")
    def get_property(self, item: DBusInt32, name: DBusStr) -> DBusVariant:
        try:
            return self.properties_for(item, [name])[name]
        except KeyError as error:
            raise DBusError(
                "com.canonical.dbusmenu.Error.InvalidProperty", "Unknown property"
            ) from error

    @dbus_method(name="AboutToShow")
    async def about_to_show(self, item: DBusInt32) -> DBusBool:
        return await self.refresh() if item == ROOT else False

    @dbus_method(name="AboutToShowGroup")
    async def about_to_show_group(self, items: ItemIds) -> MenuUpdates:
        changed = ROOT in items and await self.refresh()
        return [ROOT] if changed else [], [
            item for item in items if item != ROOT and not self._is_menu_item(item)
        ]

    async def handle_event(self, item: int, event: str) -> bool:
        if item == OPEN_GUI_ID:
            if event == "clicked":
                try:
                    await asyncio.to_thread(self.open_gui)
                except (OSError, ValueError, CalledProcessError, RuntimeError) as error:
                    logging.warning("Cannot open GUI: %s", error)
                    return False
            return True
        key = self.items.get(item)
        if key is None:
            return item == ROOT
        if event == "clicked" and self.layouts.displays:
            try:
                await asyncio.to_thread(self.activate, key, self.layouts.displays)
            except (OSError, ValueError, CalledProcessError, RuntimeError) as error:
                logging.warning("Cannot apply tray layout: %s", error)
                return False
            await self.refresh()
        return True

    @dbus_method(name="Event")
    async def event(
        self, item: DBusInt32, event: DBusStr, _data: DBusVariant, _timestamp: DBusUInt32
    ) -> None:
        await self.handle_event(item, event)

    @dbus_method(name="EventGroup")
    async def event_group(self, events: MenuEvents) -> ItemIds:
        return [item for item, event, _, _ in events if not await self.handle_event(item, event)]


def run(settings: Settings, session: layouts.LayoutSession, lock: threading.RLock) -> None:
    def read_layouts() -> LayoutChoices:
        with lock:
            displays, names, active = layouts.state(
                session=session, hyprctl=settings.hyprctl, layout_path=settings.layout_path
            )
            return LayoutChoices(display_set_from_displays(displays), names, active)

    def activate(key: LayoutKey, displays: DisplaySet) -> None:
        with lock:
            outcome = layouts.activate(
                key,
                display_set=displays,
                session=session,
                hyprctl=settings.hyprctl,
                layout_path=settings.layout_path,
            )
        if not isinstance(outcome, layouts.LayoutActivated):
            logging.warning("Cannot apply tray layout: %s", outcome)

    def open_gui() -> None:
        Popen([settings.gui_executable], stdin=DEVNULL, start_new_session=True)

    try:
        asyncio.run(publish(read_layouts, activate, open_gui))
    except (OSError, DBusError, InvalidAddressError, EOFError) as error:
        logging.info("Tray unavailable: %s", error)


async def publish(
    read_layouts: Callable[[], LayoutChoices],
    activate: Callable[[LayoutKey, DisplaySet], None],
    open_gui: Callable[[], None],
) -> None:
    bus = await MessageBus().connect()
    bus.export(ITEM_PATH, StatusNotifierItem())
    bus.export(MENU_PATH, LayoutMenu(read_layouts, activate, open_gui))
    watcher_changed = asyncio.Event()

    def watcher_owner_changed(message: Message) -> None:
        header = (message.message_type, message.sender, message.member)
        if header != (MessageType.SIGNAL, DBUS, "NameOwnerChanged"):
            return
        name, _, owner = message.body
        if name == WATCHER and owner:
            watcher_changed.set()

    bus.add_message_handler(watcher_owner_changed)
    reply = await bus.call(
        Message(
            destination=DBUS,
            path=DBUS_PATH,
            interface=DBUS,
            member="AddMatch",
            signature="s",
            body=[f"type='signal',sender='{DBUS}',member='NameOwnerChanged',arg0='{WATCHER}'"],
        )
    )
    if reply is None or reply.message_type != MessageType.METHOD_RETURN:
        bus.disconnect()
        raise DBusError(DBUS + ".Error.Failed", "Cannot watch for a session tray")
    watcher_changed.set()
    registration = asyncio.create_task(register(bus, watcher_changed))
    try:
        await bus.wait_for_disconnect()
    finally:
        registration.cancel()
        await asyncio.gather(registration, return_exceptions=True)
        bus.disconnect()


async def register(bus: MessageBus, watcher_changed: asyncio.Event) -> None:
    while True:
        await watcher_changed.wait()
        watcher_changed.clear()
        reply = await bus.call(
            Message(
                destination=WATCHER,
                path="/StatusNotifierWatcher",
                interface=WATCHER,
                member="RegisterStatusNotifierItem",
                signature="s",
                body=[ITEM_PATH],
                flags=MessageFlag.NO_AUTOSTART,
            )
        )
        if reply is not None and reply.message_type == MessageType.METHOD_RETURN:
            logging.info("Hyprdisplay tray registered")
