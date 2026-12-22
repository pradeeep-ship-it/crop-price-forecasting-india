"""Application settings.

Values come from environment variables (or a local ``.env`` file that must
never be committed). No credentials are hard-coded here.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Crop Price Forecasting API"
    environment: str = "development"
    database_url: str = "sqlite:///./crop_forecast.db"
    # Comma-separated in the environment, e.g.
    # CORS_ORIGINS=http://localhost:5173,https://example.vercel.app
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )  # Vite dev (5173) + vite preview (4173)
    auto_create_tables: bool = False
    data_gov_in_api_key: str | None = Field(default=None, repr=False)

    @field_validator("database_url")
    @classmethod
    def _normalise_postgres_url(cls, value: str) -> str:
        # Some free Postgres providers still hand out postgres:// URLs, which
        # SQLAlchemy 2.x no longer accepts.
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value[len("postgres://") :]
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value[len("postgresql://") :]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
