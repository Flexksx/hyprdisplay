from dataclasses import dataclass
from typing import Any

from core_model import DisplayScale, Rotation


@dataclass
class DisplayChange:
    x: int
    y: int
    mode: int | None
    enabled: bool
    scale: DisplayScale
    rotation: Rotation


@dataclass
class DisplayDraft:
    display: dict[str, Any]
    change: DisplayChange

    @property
    def mode(self) -> dict[str, Any]:
        index = self.change.mode
        if index is None:
            return self.display["settings"]["mode"]
        return self.display["available_modes"][index]


@dataclass(frozen=True)
class NotLoaded:
    pass


@dataclass(frozen=True)
class Unselected:
    drafts: tuple[DisplayDraft, ...]


@dataclass(frozen=True)
class Selected:
    drafts: tuple[DisplayDraft, ...]
    index: int

    def __post_init__(self) -> None:
        if not 0 <= self.index < len(self.drafts):
            raise ValueError("Selected display is no longer available")


EditorState = NotLoaded | Unselected | Selected


class LayoutModel:
    def __init__(self) -> None:
        self.state: EditorState = NotLoaded()

    @property
    def drafts(self) -> tuple[DisplayDraft, ...]:
        return () if isinstance(self.state, NotLoaded) else self.state.drafts

    @property
    def selected(self) -> int | None:
        return self.state.index if isinstance(self.state, Selected) else None

    def select(self, index: int | None) -> None:
        if isinstance(self.state, NotLoaded):
            if index is not None:
                raise ValueError("Displays have not been loaded")
            return
        self.state = (
            Unselected(self.state.drafts) if index is None else Selected(self.state.drafts, index)
        )

    def refresh(self, state: dict[str, Any]) -> None:
        drafts = []
        for display in state["displays"]:
            settings = display["settings"]
            advertised = display["available_modes"]
            mode = advertised.index(settings["mode"]) if settings["mode"] in advertised else None
            drafts.append(
                DisplayDraft(
                    display,
                    DisplayChange(
                        x=settings["position"]["x"],
                        y=settings["position"]["y"],
                        mode=mode,
                        enabled=display["enabled"],
                        scale=DisplayScale(**settings["scale"]),
                        rotation=Rotation(settings["rotation"]),
                    ),
                )
            )
        self.state = Unselected(tuple(drafts))

    def load(self, changes: list[dict[str, Any]]) -> None:
        by_connector = {item["connector"]: item for item in changes}
        if len(by_connector) != len(changes) or set(by_connector) != {
            draft.display["connector"] for draft in self.drafts
        }:
            raise ValueError("Display list has changed; refresh and try again")
        updated = []
        for draft in self.drafts:
            change = by_connector[draft.display["connector"]].copy()
            try:
                change["mode"] = draft.display["available_modes"].index(change["mode"])
            except ValueError as error:
                raise ValueError("Display modes have changed; refresh and try again") from error
            updated.append(
                DisplayDraft(
                    draft.display,
                    DisplayChange(
                        x=change["x"],
                        y=change["y"],
                        mode=change["mode"],
                        enabled=change["enabled"],
                        scale=DisplayScale(**change["scale"]),
                        rotation=Rotation(change["rotation"]),
                    ),
                )
            )
        selected = self.selected
        self.state = (
            Unselected(tuple(updated)) if selected is None else Selected(tuple(updated), selected)
        )

    def requested_displays(self) -> list[dict[str, object]]:
        return [
            {
                "key": draft.display["key"],
                "x": draft.change.x,
                "y": draft.change.y,
                "enabled": draft.change.enabled,
                "rotation": draft.change.rotation.value,
                "scale": {"value": draft.change.scale.value},
                "mode": draft.mode,
            }
            for draft in self.drafts
        ]
