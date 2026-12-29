import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]
from pydantic import BaseModel  # noqa: E402

from gui.daemon_client import request  # noqa: E402
from gui.layout_editor import LayoutModel  # noqa: E402
from gui.layout_settings.controller import LayoutSettingsController  # noqa: E402
from gui.output_settings.controller import OutputSettingsController  # noqa: E402
from gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from gui.settings import Settings  # noqa: E402
from gui.window import Window  # noqa: E402
from protocol import Failure, Request  # noqa: E402


def follow_system_color_scheme(settings: Gtk.Settings | None) -> None:
    scheme = "gtk-interface-color-scheme"
    if settings is None or settings.find_property(scheme) is None:
        return
    dark_preference = "gtk-application-prefer-dark-theme"
    theme_default = settings.get_property(dark_preference)
    updating = False

    def update(current: Gtk.Settings, *_: object) -> None:
        nonlocal updating
        if updating:
            return
        match current.get_property(scheme):
            case Gtk.InterfaceColorScheme.DARK:
                prefer_dark = True
            case Gtk.InterfaceColorScheme.LIGHT:
                prefer_dark = False
            case _:
                prefer_dark = theme_default
        if current.get_property(dark_preference) == prefer_dark:
            return
        updating = True
        try:
            current.set_property(dark_preference, prefer_dark)
        finally:
            updating = False

    settings.connect(f"notify::{scheme}", update)
    update(settings)


def main() -> None:
    app = Gtk.Application(application_id="org.hyprdisplay.Gui")
    model = LayoutModel()
    settings = Settings()

    def daemon[Reply: BaseModel](message: Request, *, reply_type: type[Reply]) -> Reply | Failure:
        return request(message, reply_type=reply_type, settings=settings)

    canvas = OutputsCanvasController(model)
    output = OutputSettingsController(model)
    layout = LayoutSettingsController(model, daemon)
    app.connect("startup", lambda _: follow_system_color_scheme(Gtk.Settings.get_default()))
    app.connect(
        "activate", lambda application: Window(application, canvas, output, layout).present()
    )
    app.run()


if __name__ == "__main__":
    main()
