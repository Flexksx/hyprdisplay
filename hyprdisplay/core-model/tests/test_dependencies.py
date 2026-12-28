import ast
import sys
from collections.abc import Iterator
from pathlib import Path


def imported_packages(source: str) -> Iterator[str]:
    for node in ast.walk(ast.parse(source)):
        match node:
            case ast.Import(names=names):
                yield from (alias.name.partition(".")[0] for alias in names)
            case ast.ImportFrom(module=str(module), level=0):
                yield module.partition(".")[0]


def test_core_only_imports_its_own_code_and_the_standard_library() -> None:
    source_root = Path(__file__).resolve().parents[1] / "src" / "core_model"
    allowed = sys.stdlib_module_names | {"core_model"}
    forbidden = sorted(
        (str(path.relative_to(source_root)), package)
        for path in source_root.rglob("*.py")
        for package in imported_packages(path.read_text())
        if package not in allowed
    )

    assert forbidden == []
