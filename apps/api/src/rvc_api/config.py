"""Server configuration (environment variables prefixed ``RVC_``). Validated at startup."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RVC_", env_file=".env", extra="ignore")

    env: str = "development"  # development | test | production
    database_url: str = "sqlite:///./var/rvc.db"
    secret_key: str = Field("dev-insecure-change-me", min_length=16)
    storage_backend: str = "fs"  # fs | s3
    storage_path: str = "./var/storage"
    s3_endpoint: str | None = None
    s3_bucket: str = "researchvc"
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    redis_url: str | None = None
    auth_mode: str = "local"  # local | jwt | both
    allow_registration: bool = True
    jwt_secret: str | None = None  # e.g. Supabase JWT secret (HS256)
    jwt_audience: str | None = "authenticated"
    jwt_issuer: str | None = None
    session_days: int = 14
    cors_origins: list[str] = ["http://localhost:3000"]
    public_url: str = "http://localhost:8000"
    rate_limit_per_minute: int = 600
    auth_rate_limit_per_minute: int = 20
    inline_jobs: bool = False  # run background jobs synchronously (tests / tiny deployments)
    max_pack_bytes: int = 64 * 1024 * 1024
    max_object_bytes: int = 50 * 1024 * 1024 * 1024
    signed_url_ttl: int = 900
    sentry_dsn: str | None = None
    ai_provider_keys_from_env: bool = True
    data_retention_days: int | None = None
    demo_mode: bool = False

    @field_validator("database_url")
    @classmethod
    def _db_url(cls, v: str) -> str:
        # Hosting providers (Render, Heroku, …) hand out postgres:// or postgresql:// URLs; we ship psycopg 3.
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @field_validator("auth_mode")
    @classmethod
    def _auth_mode(cls, v: str) -> str:
        if v not in ("local", "jwt", "both"):
            raise ValueError("auth_mode must be local, jwt or both")
        return v

    @field_validator("storage_backend")
    @classmethod
    def _storage(cls, v: str) -> str:
        if v not in ("fs", "s3"):
            raise ValueError("storage_backend must be fs or s3")
        return v

    def validate_for_production(self) -> list[str]:
        problems = []
        if self.env == "production":
            if self.secret_key.startswith("dev-") or len(self.secret_key) < 32:
                problems.append("RVC_SECRET_KEY must be a random value of at least 32 characters")
            if self.database_url.startswith("sqlite"):
                problems.append("use PostgreSQL in production (RVC_DATABASE_URL)")
            if self.auth_mode in ("jwt", "both") and not self.jwt_secret:
                problems.append("RVC_JWT_SECRET is required for jwt auth")
            if self.storage_backend == "s3" and not (self.s3_access_key and self.s3_secret_key):
                problems.append("S3 credentials are required for the s3 storage backend")
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()
