from functools import partial

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402  # ty: ignore[missing-module-member]

from hyprdisplay_gui.daemon_client import request  # noqa: E402
from hyprdisplay_gui.layout_editor import LayoutModel  # noqa: E402
from hyprdisplay_gui.layout_settings.controller import LayoutSettingsController  # noqa: E402
from hyprdisplay_gui.output_settings.controller import OutputSettingsController  # noqa: E402
from hyprdisplay_gui.outputs_canvas.controller import OutputsCanvasController  # noqa: E402
from hyprdisplay_gui.settings import Settings  # noqa: E402
from hyprdisplay_gui.window import Window  # noqa: E402


def main() -> None:
    app = Gtk.Application(application_id="org.hyprdisplay.Gui")
    model = LayoutModel()
    daemon = partial(request, settings=Settings())
    canvas = OutputsCanvasController(model)
    output = OutputSettingsController(model)
    layout = LayoutSettingsController(model, daemon)
    app.connect(
        "activate", lambda application: Window(application, canvas, output, layout).present()
    )
    app.run()


if __name__ == "__main__":
    main()
