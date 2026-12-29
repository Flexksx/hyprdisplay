from gui.layout_editor import EditorState, LayoutModel, move_selected, select


class OutputsCanvasController:
    def __init__(self, model: LayoutModel) -> None:
        self.model = model

    def select(self, index: int | None) -> EditorState:
        self.model.state = select(self.model.state, index)
        return self.model.state

    def move_selected(self, x: int, y: int) -> EditorState:
        self.model.state = move_selected(self.model.state, x, y)
        return self.model.state
