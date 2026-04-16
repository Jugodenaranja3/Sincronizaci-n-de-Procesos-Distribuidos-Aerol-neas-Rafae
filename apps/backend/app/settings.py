"""Configuración de runtime (env). Los valores de negocio viven en config/app_settings.py."""

from functools import lru_cache
from pathlib import Path
import sys

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    node_id: str = Field(default="NODE_1", alias="NODE_ID")
    postgres_url_node_1: str | None = Field(default="postgresql+psycopg://arp:arp_dev_secret@localhost:55432/arp_node1", alias="POSTGRES_URL_NODE_1")
    postgres_url_node_2: str | None = Field(default="postgresql+psycopg://arp:arp_dev_secret@localhost:55433/arp_node2", alias="POSTGRES_URL_NODE_2")
    mongodb_url: str = Field(default="mongodb://localhost:27017", alias="MONGODB_URL")
    mongodb_db_name: str = Field(default="arp_node3", alias="MONGODB_DB_NAME")
    backend_host: str = Field(default="0.0.0.0", alias="BACKEND_HOST")
    backend_port: int = Field(default=8000, alias="BACKEND_PORT")
    jwt_secret: str = Field(default="arp_dev_jwt_secret", alias="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_issuer: str = Field(default="https://aerolineas-arp.local", alias="JWT_ISSUER")

    @property
    def postgres_url(self) -> str | None:
        if self.node_id == "NODE_1":
            return self.postgres_url_node_1
        if self.node_id == "NODE_2":
            return self.postgres_url_node_2
        return None


@lru_cache
def get_config() -> AppConfig:
    return AppConfig()


POSTGRES_URL_NODE_1 = get_config().postgres_url_node_1
POSTGRES_URL_NODE_2 = get_config().postgres_url_node_2


def clear_config_cache() -> None:
    get_config.cache_clear()


def repo_root() -> Path:
    return _REPO_ROOT
