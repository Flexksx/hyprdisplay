from typing import Any


class LayoutModel:
    def __init__(self) -> None:
        self.displays: list[dict[str, Any]] = []
        self.changes: list[dict[str, Any]] = []
        self.selected: int | None = None

    def refresh(self, state: dict[str, Any]) -> None:
        displays = state["displays"]
        changes = []
        for display in displays:
            settings = display["settings"]
            try:
                mode = display["available_modes"].index(settings["mode"])
            except ValueError as error:
                raise ValueError(
                    f"Current mode is not available for {display['connector']}"
                ) from error
            changes.append(
                {
                    "connector": display["connector"],
                    "x": settings["position"]["x"],
                    "y": settings["position"]["y"],
                    "mode": mode,
                    "enabled": display["enabled"],
                    "scale": settings["scale"],
                    "rotation": settings["rotation"],
                }
            )
        self.displays = displays
        self.changes = changes

    def load(self, changes: list[dict[str, Any]]) -> None:
        by_connector = {item["connector"]: item for item in changes}
        if len(by_connector) != len(self.displays) or set(by_connector) != {
            display["connector"] for display in self.displays
        }:
            raise ValueError("Display list has changed; refresh and try again")
        updated = []
        for display in self.displays:
            change = by_connector[display["connector"]].copy()
            try:
                change["mode"] = display["available_modes"].index(change["mode"])
            except ValueError as error:
                raise ValueError("Display modes have changed; refresh and try again") from error
            updated.append(change)
        self.changes = updated

    def requested_displays(self) -> list[dict[str, object]]:
        return [
            change
            | {"identity": display["identity"], "mode": display["available_modes"][change["mode"]]}
            for display, change in zip(self.displays, self.changes, strict=True)
        ]
