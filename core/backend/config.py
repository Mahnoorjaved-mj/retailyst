"""App settings, read from environment variables and the root .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    database_url: str
    jwt_secret: str
    jwt_access_minutes: int = 15
    jwt_refresh_days: int = 7
    cors_origins: str = "http://localhost:5173"
    super_admin_email: str | None = None
    super_admin_password: str | None = None

    # Links in emails (invite, password reset) point to the frontend.
    frontend_url: str = "http://localhost:5173"
    invite_hours: int = 72
    reset_minutes: int = 60

    # Email. If SMTP_HOST is empty, emails are printed to the console instead.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "Retailyst <no-reply@retailyst.local>"

    # POS webhook (Phase 3). Each key's secret is derived from this master secret.
    # If empty, the webhook is turned off.
    webhook_signing_secret: str | None = None
    webhook_max_age_seconds: int = 300
    webhook_max_body_bytes: int = 1024 * 1024
    webhook_rate_per_minute: int = 120  # requests per store per minute

    # Background jobs (APScheduler inside the API process). Off when ENV=test.
    scheduler_enabled: bool = True
    assortment_rerun_minutes: int = 15

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        # Neon gives "postgresql://..."; SQLAlchemy needs the psycopg 3 driver name.
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
