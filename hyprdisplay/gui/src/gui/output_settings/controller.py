from core_model import DisplayScale, Rotation
from core_model.display import DisplayMode
from gui.layout_editor import (
    EditorState,
    LayoutModel,
    set_selected_enabled,
    set_selected_mode,
    set_selected_rotation,
    set_selected_scale,
)

ROTATIONS = tuple(Rotation)
ROTATION_LABELS = ("Normal", "90° clockwise", "180°", "270° clockwise")


class OutputSettingsController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def set_mode(self, mode: DisplayMode) -> EditorState:
        self.model.state = set_selected_mode(self.model.state, mode)
        return self.model.state

    def set_enabled(self, *, enabled: bool) -> EditorState:
        self.model.state = set_selected_enabled(self.model.state, enabled=enabled)
        return self.model.state

    def set_scale(self, scale: DisplayScale) -> EditorState:
        self.model.state = set_selected_scale(self.model.state, scale)
        return self.model.state

    def set_rotation(self, rotation: Rotation) -> EditorState:
        self.model.state = set_selected_rotation(self.model.state, rotation)
        return self.model.state
