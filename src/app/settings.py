from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    db_path: str = "./data/jobs.sqlite3"
    user_agent: str = "LocalJobAggregator/0.1 (+local)"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def db_path_abs(self) -> Path:
        return Path(self.db_path).expanduser().resolve()
