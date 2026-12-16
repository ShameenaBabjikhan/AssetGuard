"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "AssetGuard AI"
    APP_VERSION: str = "1.0.0"

    DATABASE_URL: str = "postgresql+psycopg://assetguard:assetguard_dev_password@localhost:5432/assetguard_db"
    JWT_SECRET_KEY: str = "dev-only-override-in-env-assetguard-secret-key"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if isinstance(v, str):
            if v.startswith("postgres://"):
                return "postgresql+psycopg://" + v[len("postgres://"):]
            if v.startswith("postgresql://"):
                return "postgresql+psycopg://" + v[len("postgresql://"):]
        return v
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    MODEL_PATH: str = str(ROOT_DIR / "ml" / "models" / "failure_classifier.joblib")
    RUL_MODEL_PATH: str = str(ROOT_DIR / "ml" / "models" / "rul_regressor.joblib")
    MODEL_METADATA_PATH: str = str(ROOT_DIR / "ml" / "models" / "model_metadata.json")

    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    FRONTEND_URL: str = "http://localhost:3000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origin_list(self) -> List[str]:
        origins = {o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()}
        if self.FRONTEND_URL:
            origins.add(self.FRONTEND_URL.strip())
        return sorted(origins)

    def resolve_path(self, raw_path: str) -> Path:
        p = Path(raw_path)
        if p.is_absolute():
            return p
        return (BACKEND_DIR / p).resolve()


@lru_cache()
def get_settings() -> Settings:
    return Settings()
