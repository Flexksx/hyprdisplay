from hyprdisplay_gui.layout_editor import LayoutModel


class OutputsCanvasController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def select(self, index: int | None) -> None:
        self.model.select(index)

    def move(self, index: int, x: int, y: int) -> None:
        self.model.drafts[index].change.x = x
        self.model.drafts[index].change.y = y
