import os
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HYPRDISPLAY_")

    ipc_socket: Path = Field(
        default_factory=lambda: Path(os.environ["XDG_RUNTIME_DIR"]) / "hyprdisplay.sock"
    )
    gui_timeout: float = Field(default=5, gt=0)
