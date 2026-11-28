"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


# Load both project-root .env and backend/.env if present (project root preserves existing tested keys)
BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent

if (PROJECT_ROOT / ".env").exists():
    load_dotenv(PROJECT_ROOT / ".env", override=False)
if (BACKEND_DIR / ".env").exists():
    load_dotenv(BACKEND_DIR / ".env", override=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Voxara API"
    app_version: str = "1.0.0"
    app_env: str = "development"  # "development" or "production"

    # External AI Providers (backend-only; dev fallback strictly disabled in production)
    sarvam_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = ""
    allow_dev_api_key_fallback: bool = False

    # Server-side encryption key for per-user encrypted API credentials (set via env in deployment)
    api_key_encryption_secret: str = ""

    # Supabase PostgreSQL & Storage
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    storage_bucket: str = "insurevoice-assets"

    # CORS & Frontend
    frontend_url: str = "http://localhost:3000"

    # Runtime & Privacy Controls
    retain_raw_audio: bool = False
    max_audio_upload_mb: int = 100
    sync_transcription_max_seconds: int = 28
    dev_auth_mode: bool = True

    # Local storage paths (used when Supabase is not yet configured or for temporary audio processing)
    local_data_dir: str = str(BACKEND_DIR / "data")
    local_storage_dir: str = str(BACKEND_DIR / "storage")

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in ("prod", "production")

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_service_role_key.strip())

    @property
    def supabase_auth_configured(self) -> bool:
        return bool(self.supabase_url.strip() and self.supabase_anon_key.strip())

    @property
    def cors_origins(self) -> List[str]:
        origins = [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
        ]
        for origin in self.frontend_url.split(","):
            cleaned = origin.strip().rstrip("/")
            if cleaned and cleaned not in origins:
                origins.append(cleaned)
        return origins

    @property
    def max_audio_upload_bytes(self) -> int:
        return self.max_audio_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.local_data_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.local_storage_dir).mkdir(parents=True, exist_ok=True)
    (Path(settings.local_storage_dir) / "audio").mkdir(parents=True, exist_ok=True)
    (Path(settings.local_storage_dir) / "reports").mkdir(parents=True, exist_ok=True)
    return settings
