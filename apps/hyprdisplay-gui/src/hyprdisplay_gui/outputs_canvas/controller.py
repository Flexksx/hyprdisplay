from hyprdisplay_gui.layout_model import LayoutModel


class OutputsCanvasController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def select(self, index: int | None) -> None:
        self.model.selected = index

    def move(self, index: int, x: int, y: int) -> None:
        self.model.changes[index]["x"] = x
        self.model.changes[index]["y"] = y
