from hyprdisplay_daemon.display import DisplayScale, Rotation

from hyprdisplay_gui.layout_editor import LayoutModel

ROTATIONS = tuple(Rotation)


class OutputSettingsController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def select_mode(self, index: int, mode: int) -> None:
        draft = self.model.drafts[index]
        if not 0 <= mode < len(draft.display["available_modes"]):
            raise ValueError("Display mode is no longer available")
        draft.change.mode = mode

    def set_enabled(self, index: int, *, enabled: bool) -> None:
        self.model.drafts[index].change.enabled = enabled

    def set_scale(self, index: int, scale: float) -> None:
        self.model.drafts[index].change.scale = DisplayScale(scale)

    def set_rotation(self, index: int, rotation: int) -> None:
        self.model.drafts[index].change.rotation = Rotation(rotation)
