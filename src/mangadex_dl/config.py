"""Configuration and persistent storage paths for mangadex-dl."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from platformdirs import user_config_dir
from pydantic import BaseModel, Field

APP_NAME = "mangadex-dl"
API_BASE_URL = "https://api.mangadex.org"
AUTH_TOKEN_URL = "https://auth.mangadex.org/realms/mangadex/protocol/openid-connect/token"
CDN_COVERS_URL = "https://uploads.mangadex.org/covers"
USER_AGENT = "mangadex-dl/0.1.0 (https://github.com/mangadex-dl)"


class AuthCredentials(BaseModel):
    """Persisted OAuth2 Personal Client credentials and tokens."""

    client_id: str
    client_secret: str
    username: str
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    expires_at: float = 0.0
    refresh_expires_at: float = 0.0


class AppConfig(BaseModel):
    """User preferences stored in config.json."""

    output_dir: str = Field(default="./downloads")
    default_format: str = Field(default="cbz")  # "cbz" or "raw"
    default_languages: list[str] = Field(default_factory=lambda: ["en"])
    data_saver: bool = False
    max_concurrent_chapters: int = 2
    max_concurrent_pages: int = 4


def get_config_dir() -> Path:
    """Return the user config directory, creating it if needed."""
    path = Path(user_config_dir(APP_NAME))
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_credentials_path() -> Path:
    return get_config_dir() / "credentials.json"


def get_config_path() -> Path:
    return get_config_dir() / "config.json"


def load_credentials(path: Optional[Path] = None) -> Optional[AuthCredentials]:
    target = path or get_credentials_path()
    if not target.exists():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return AuthCredentials.model_validate(data)
    except Exception:
        return None


def save_credentials(creds: AuthCredentials, path: Optional[Path] = None) -> Path:
    target = path or get_credentials_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(creds.model_dump_json(indent=2), encoding="utf-8")
    return target


def delete_credentials(path: Optional[Path] = None) -> bool:
    target = path or get_credentials_path()
    if target.exists():
        target.unlink()
        return True
    return False


def load_config(path: Optional[Path] = None) -> AppConfig:
    target = path or get_config_path()
    if not target.exists():
        return AppConfig()
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return AppConfig.model_validate(data)
    except Exception:
        return AppConfig()


def save_config(cfg: AppConfig, path: Optional[Path] = None) -> Path:
    target = path or get_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(cfg.model_dump_json(indent=2), encoding="utf-8")
    return target
