"""Configuration management for NEXUS AI Studio.

Loads settings from environment variables and an optional local .env file.
Never logs or serializes raw credential values in API responses.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


ROOT_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(env_path: Path) -> None:
    """Populate os.environ from a local .env file without overriding existing env vars."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return int(raw.strip())


@dataclass(frozen=True)
class Settings:
    """Typed application configuration."""

    app_name: str
    env: str
    api_host: str
    api_port: int
    cors_origins: List[str]
    database_url: str
    storage_dir: Path

    llm_provider: str
    llm_base_url: str
    llm_model: str
    llm_api_key: str

    image_provider: str
    video_provider: str
    comfyui_url: str

    tts_provider: str
    music_provider: str
    sfx_provider: str
    captions_provider: str

    auto_publish_enabled: bool
    require_human_approval: bool
    daily_publish_limit: int
    default_made_for_kids: bool
    default_synthetic_media_disclosure: bool

    youtube_client_id: str
    youtube_client_secret: str
    youtube_refresh_token: str
    meta_app_id: str
    meta_app_secret: str
    meta_access_token: str
    instagram_ig_user_id: str
    facebook_page_id: str

    extra: Dict[str, str] = field(default_factory=dict)

    @property
    def jobs_dir(self) -> Path:
        return self.storage_dir / "jobs"

    @property
    def outputs_dir(self) -> Path:
        return self.storage_dir / "outputs"

    @property
    def db_dir(self) -> Path:
        return self.storage_dir / "db"

    @property
    def logs_dir(self) -> Path:
        return self.storage_dir / "logs"

    def security_status(self) -> Dict[str, object]:
        """Return safe credential presence flags and publishing gate settings."""
        return {
            "auto_publish_enabled": self.auto_publish_enabled,
            "require_human_approval": self.require_human_approval,
            "daily_publish_limit": self.daily_publish_limit,
            "default_made_for_kids": self.default_made_for_kids,
            "default_synthetic_media_disclosure": self.default_synthetic_media_disclosure,
            "credentials_configured": {
                "llm_api_key": bool(self.llm_api_key),
                "youtube_oauth": bool(
                    self.youtube_client_id and self.youtube_client_secret and self.youtube_refresh_token
                ),
                "meta_instagram": bool(self.meta_access_token and self.instagram_ig_user_id),
                "meta_facebook": bool(self.meta_access_token and self.facebook_page_id),
            },
        }


def load_settings(env_file: Path | None = None) -> Settings:
    """Load application settings from environment and optional .env file."""
    _load_dotenv(env_file or (ROOT_DIR / ".env"))
    storage_dir = Path(os.getenv("NEXUS_STORAGE_DIR", str(ROOT_DIR / "storage")))
    default_db = f"sqlite:///{(storage_dir / 'db' / 'nexus_studio.db').as_posix()}"
    cors_raw = os.getenv(
        "NEXUS_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    )
    return Settings(
        app_name=os.getenv("NEXUS_APP_NAME", "NEXUS AI Studio"),
        env=os.getenv("NEXUS_ENV", "development"),
        api_host=os.getenv("NEXUS_API_HOST", "127.0.0.1"),
        api_port=_env_int("NEXUS_API_PORT", 8000),
        cors_origins=[x.strip() for x in cors_raw.split(",") if x.strip()],
        database_url=os.getenv("NEXUS_DATABASE_URL", default_db),
        storage_dir=storage_dir,
        llm_provider=os.getenv("NEXUS_LLM_PROVIDER", "local_rule_engine"),
        llm_base_url=os.getenv("NEXUS_LLM_BASE_URL", "http://127.0.0.1:11434/v1"),
        llm_model=os.getenv("NEXUS_LLM_MODEL", "qwen2.5:7b-instruct"),
        llm_api_key=os.getenv("NEXUS_LLM_API_KEY", ""),
        image_provider=os.getenv("NEXUS_IMAGE_PROVIDER", "procedural_2d_illustrator"),
        video_provider=os.getenv("NEXUS_VIDEO_PROVIDER", "layered_2d_motion_fallback"),
        comfyui_url=os.getenv("NEXUS_COMFYUI_URL", ""),
        tts_provider=os.getenv("NEXUS_TTS_PROVIDER", "piper_or_fallback"),
        music_provider=os.getenv("NEXUS_MUSIC_PROVIDER", "procedural_chime_music"),
        sfx_provider=os.getenv("NEXUS_SFX_PROVIDER", "procedural_sfx"),
        captions_provider=os.getenv("NEXUS_CAPTIONS_PROVIDER", "ass_subtitle_generator"),
        auto_publish_enabled=_env_bool("NEXUS_AUTO_PUBLISH_ENABLED", False),
        require_human_approval=_env_bool("NEXUS_REQUIRE_HUMAN_APPROVAL", True),
        daily_publish_limit=_env_int("NEXUS_DAILY_PUBLISH_LIMIT", 2),
        default_made_for_kids=_env_bool("NEXUS_DEFAULT_MADE_FOR_KIDS", True),
        default_synthetic_media_disclosure=_env_bool(
            "NEXUS_DEFAULT_SYNTHETIC_MEDIA_DISCLOSURE", True
        ),
        youtube_client_id=os.getenv("YOUTUBE_CLIENT_ID", ""),
        youtube_client_secret=os.getenv("YOUTUBE_CLIENT_SECRET", ""),
        youtube_refresh_token=os.getenv("YOUTUBE_REFRESH_TOKEN", ""),
        meta_app_id=os.getenv("META_APP_ID", ""),
        meta_app_secret=os.getenv("META_APP_SECRET", ""),
        meta_access_token=os.getenv("META_ACCESS_TOKEN", ""),
        instagram_ig_user_id=os.getenv("INSTAGRAM_IG_USER_ID", ""),
        facebook_page_id=os.getenv("FACEBOOK_PAGE_ID", ""),
    )
