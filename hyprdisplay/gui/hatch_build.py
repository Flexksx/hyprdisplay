import subprocess
from pathlib import Path

from hatchling.builders.hooks.plugin.interface import BuildHookInterface


class BlueprintBuildHook(BuildHookInterface):
    def initialize(self, _version: str, _build_data: dict[str, object]) -> None:
        subprocess.run(["sh", Path(self.root) / "compile-blueprints.sh"], check=True)
