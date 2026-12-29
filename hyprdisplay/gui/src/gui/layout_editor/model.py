from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace

from core_model import DisplayScale, Rotation
from core_model.display import (
    Display,
    DisplayKey,
    DisplayMode,
    DisplaySettings,
    Position,
)
from core_model.layout import CustomLayoutKey


@dataclass(frozen=True, slots=True)
class DisplayChange:
    x: int
    y: int
    mode: DisplayMode
    enabled: bool
    scale: DisplayScale
    rotation: Rotation

    def to_settings(self) -> DisplaySettings:
        return DisplaySettings(
            mode=self.mode,
            position=Position(self.x, self.y),
            scale=self.scale,
            rotation=self.rotation,
            enabled=self.enabled,
        )


@dataclass(frozen=True, slots=True)
class DisplayDraft:
    display: Display
    change: DisplayChange

    def __post_init__(self) -> None:
        live_mode = self.display.settings.mode
        if self.change.mode not in self.display.available_modes and self.change.mode != live_mode:
            raise ValueError("Display mode is not available for this display")

    @property
    def key(self) -> DisplayKey:
        return self.display.key


@dataclass(frozen=True, slots=True)
class NonEmptyDrafts:
    items: tuple[DisplayDraft, ...]

    def __post_init__(self) -> None:
        if not self.items:
            raise ValueError("Draft list must not be empty")


@dataclass(frozen=True, slots=True)
class Unselected:
    pass


@dataclass(frozen=True, slots=True)
class Selected:
    index: int


type Selection = Unselected | Selected


@dataclass(frozen=True, slots=True)
class DefaultTarget:
    pass


@dataclass(frozen=True, slots=True)
class NamedTarget:
    key: CustomLayoutKey


type LayoutTarget = DefaultTarget | NamedTarget


@dataclass(frozen=True, slots=True)
class NotLoaded:
    pass


@dataclass(frozen=True, slots=True)
class NoDisplays:
    pass


@dataclass(frozen=True, slots=True)
class Editing:
    drafts: NonEmptyDrafts
    layouts: tuple[CustomLayoutKey, ...]
    target: LayoutTarget
    selection: Selection
    baseline: NonEmptyDrafts

    def __post_init__(self) -> None:
        if isinstance(self.selection, Selected) and not 0 <= self.selection.index < len(
            self.drafts.items
        ):
            raise ValueError("Selected display is no longer available")
        if tuple(draft.key for draft in self.baseline.items) != tuple(
            draft.key for draft in self.drafts.items
        ):
            raise ValueError("Draft baseline must match the connected displays")

    @property
    def dirty(self) -> bool:
        return self.drafts.items != self.baseline.items

    @property
    def display_keys(self) -> tuple[DisplayKey, ...]:
        return tuple(draft.key for draft in self.drafts.items)


type EditorState = NotLoaded | NoDisplays | Editing


class LayoutModel:
    def __init__(self) -> None:
        self.state: EditorState = NotLoaded()

    @property
    def drafts(self) -> tuple[DisplayDraft, ...]:
        return self.state.drafts.items if isinstance(self.state, Editing) else ()

    @property
    def selected(self) -> int | None:
        if isinstance(self.state, Editing) and isinstance(self.state.selection, Selected):
            return self.state.selection.index
        return None


def draft_from_display(display: Display) -> DisplayDraft:
    settings = display.settings
    return DisplayDraft(
        display,
        DisplayChange(
            x=settings.position.x,
            y=settings.position.y,
            mode=settings.mode,
            enabled=settings.enabled,
            scale=settings.scale,
            rotation=settings.rotation,
        ),
    )


def load_state(
    displays: Iterable[Display],
    layouts: tuple[CustomLayoutKey, ...],
    active: CustomLayoutKey | None,
) -> NoDisplays | Editing:
    drafts = tuple(draft_from_display(display) for display in displays)
    if not drafts:
        return NoDisplays()
    non_empty = NonEmptyDrafts(drafts)
    return Editing(
        drafts=non_empty,
        layouts=layouts,
        target=DefaultTarget() if active is None else NamedTarget(active),
        selection=Unselected(),
        baseline=non_empty,
    )


def editing_of(state: EditorState) -> Editing | None:
    return state if isinstance(state, Editing) else None


def selected_draft(state: EditorState) -> DisplayDraft | None:
    if isinstance(state, Editing) and isinstance(state.selection, Selected):
        return state.drafts.items[state.selection.index]
    return None


def select(state: EditorState, index: int | None) -> EditorState:
    match state:
        case Editing():
            selection: Selection = Unselected() if index is None else Selected(index)
            return replace(state, selection=selection)
        case NoDisplays():
            if index is None:
                return state
            raise ValueError("No displays are connected")
        case NotLoaded():
            if index is None:
                return state
            raise ValueError("Displays have not been loaded")
    raise AssertionError("Unhandled editor state")


def _update_selected(
    state: EditorState, update: Callable[[DisplayDraft], DisplayDraft]
) -> EditorState:
    match state:
        case Editing() as editing:
            match editing.selection:
                case Selected(index=index):
                    items = list(editing.drafts.items)
                    items[index] = update(items[index])
                    return replace(editing, drafts=NonEmptyDrafts(tuple(items)))
                case Unselected():
                    raise ValueError("No display is selected")
        case NoDisplays() | NotLoaded():
            raise ValueError("No display is selected")
    raise AssertionError("Unhandled editor state")


def move_selected(state: EditorState, x: int, y: int) -> EditorState:
    def moved(draft: DisplayDraft) -> DisplayDraft:
        return replace(draft, change=replace(draft.change, x=x, y=y))

    return _update_selected(state, moved)


def set_selected_mode(state: EditorState, mode: DisplayMode) -> EditorState:
    def changed(draft: DisplayDraft) -> DisplayDraft:
        return replace(draft, change=replace(draft.change, mode=mode))

    return _update_selected(state, changed)


def set_selected_enabled(state: EditorState, *, enabled: bool) -> EditorState:
    def changed(draft: DisplayDraft) -> DisplayDraft:
        return replace(draft, change=replace(draft.change, enabled=enabled))

    return _update_selected(state, changed)


def set_selected_scale(state: EditorState, scale: DisplayScale) -> EditorState:
    def changed(draft: DisplayDraft) -> DisplayDraft:
        return replace(draft, change=replace(draft.change, scale=scale))

    return _update_selected(state, changed)


def set_selected_rotation(state: EditorState, rotation: Rotation) -> EditorState:
    def changed(draft: DisplayDraft) -> DisplayDraft:
        return replace(draft, change=replace(draft.change, rotation=rotation))

    return _update_selected(state, changed)


def with_layouts(state: EditorState, layouts: tuple[CustomLayoutKey, ...]) -> EditorState:
    match state:
        case Editing():
            return replace(state, layouts=layouts)
        case NoDisplays() | NotLoaded():
            raise ValueError("Displays have not been loaded")
    raise AssertionError("Unhandled editor state")
