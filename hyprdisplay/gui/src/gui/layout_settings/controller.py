from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from gui.layout_editor import LayoutModel


@dataclass(frozen=True)
class Profiles:
    names: list[str]
    active: str | None


class LayoutSettingsController:
    def __init__(self, model: LayoutModel, request: Callable[..., Any]) -> None:
        self.model = model
        self.request = request
        self.editing: str | None = None

    def refresh(self) -> Profiles:
        state = self.request("state")
        profiles = Profiles(list(state["layouts"]), state["active_profile"])
        self.model.refresh(state)
        self.editing = profiles.active
        return profiles

    def activate(self, name: str | None) -> None:
        keys = [draft.display["key"] for draft in self.model.drafts]
        self.request("activate", name=name, keys=keys)

    def apply(self) -> None:
        displays = self.model.requested_displays()
        if self.editing is None:
            self.request("apply", displays=displays)
        else:
            self.request("apply_named", name=self.editing, displays=displays)

    def load(self, name: str) -> None:
        self.model.load(self.request("load", name=name))

    def save(self, name: str) -> list[str]:
        self.request("save", name=name, displays=self.model.requested_displays())
        return list(self.request("state")["layouts"])

    def delete(self, name: str) -> list[str]:
        return list(self.request("delete", name=name))
