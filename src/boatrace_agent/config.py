from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = Field(
        default="mysql+pymysql://boatrace:boatrace@mysql:3306/boatrace?charset=utf8mb4",
        alias="DATABASE_URL",
    )
    config_path: Path = Field(default=Path("configs/base.yaml"), alias="CONFIG_PATH")
    llm_enabled: bool = Field(default=False, alias="LLM_ENABLED")
    llm_api_key: str | None = Field(default=None, alias="LLM_API_KEY")
    llm_model: str | None = Field(default=None, alias="LLM_MODEL")


def load_yaml_config(path: Path | None = None) -> dict[str, Any]:
    config_path = path or get_settings().config_path
    if not config_path.exists():
        return {}
    with config_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
