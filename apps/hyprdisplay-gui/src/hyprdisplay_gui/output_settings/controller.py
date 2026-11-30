from hyprdisplay_gui.layout_model import LayoutModel


class OutputSettingsController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def select_mode(self, index: int, mode: int) -> None:
        self.model.changes[index]["mode"] = mode

    def set_enabled(self, index: int, *, enabled: bool) -> None:
        self.model.changes[index]["enabled"] = enabled

    def set_scale(self, index: int, scale: float) -> None:
        self.model.changes[index]["scale"] = {"value": scale}

    def set_rotation(self, index: int, rotation: int) -> None:
        self.model.changes[index]["rotation"] = rotation
