import json

from pydantic import TypeAdapter

from hyprdisplay_daemon.display.domain import Display, DisplayIdentity
from hyprdisplay_daemon.layout.domain import Layout, NamedLayout
from hyprdisplay_daemon.settings import Settings

LAYOUTS = TypeAdapter(list[Layout])


def load_layouts() -> list[Layout]:
    path = Settings().layout_path
    if not path.exists():
        return []
    return LAYOUTS.validate_json(path.read_text())


def load_layout(identity: frozenset[DisplayIdentity]) -> Layout | None:
    return next((layout for layout in load_layouts() if layout.identity == identity), None)


def save_layout(layout: Layout) -> None:
    layouts = [item for item in load_layouts() if item.identity != layout.identity]
    layouts.append(layout)
    path = Settings().layout_path
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(LAYOUTS.dump_python(layouts, mode="json"), indent=2))
    temporary.replace(path)


NAMED_LAYOUTS = TypeAdapter(list[NamedLayout])
LEGACY_NAMED_LAYOUTS = TypeAdapter(dict[str, Layout])


def named_layouts() -> list[NamedLayout]:
    path = Settings().layout_path.with_name("named-layouts.json")
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    if isinstance(data, dict):
        return [
            NamedLayout(name, layout)
            for name, layout in LEGACY_NAMED_LAYOUTS.validate_python(data).items()
        ]
    return NAMED_LAYOUTS.validate_python(data)


def write_named_layouts(layouts: list[NamedLayout]) -> None:
    path = Settings().layout_path.with_name("named-layouts.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(NAMED_LAYOUTS.dump_python(layouts, mode="json"), indent=2))
    temporary.replace(path)


def layouts_for(displays: list[Display]) -> list[NamedLayout]:
    identity = frozenset(display.identity for display in displays)
    return [
        item
        for item in named_layouts()
        if item.layout.identity == identity and len(item.layout.displays) == len(displays)
    ]
