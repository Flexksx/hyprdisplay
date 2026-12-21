from collections.abc import Callable
from typing import Any

from hyprdisplay_gui.layout_editor import LayoutModel


class LayoutSettingsController:
    def __init__(self, model: LayoutModel, request: Callable[..., Any]) -> None:
        self.model = model
        self.request = request

    def refresh(self) -> list[str]:
        state = self.request("state")
        layouts: list[str] = list(state["layouts"])
        self.model.refresh(state)
        return layouts

    def apply(self) -> None:
        self.request("apply", displays=self.model.requested_displays())

    def load(self, name: str) -> None:
        self.model.load(self.request("load", name=name))

    def save(self, name: str) -> list[str]:
        self.request("save", name=name, displays=self.model.requested_displays())
        return list(self.request("state")["layouts"])

    def delete(self, name: str) -> list[str]:
        return list(self.request("delete", name=name))
