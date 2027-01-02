from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_LOCAL_HOST_TOKENS = ("localhost", "127.0.0.1", "[::1]")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    deploy_profile: Literal["enterprise", "free_single_node"] = "enterprise"
    debug: bool = False
    app_name: str = "MedRecon AI"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    web_concurrency: int = Field(default=4, ge=1, le=32)
    cors_allowed_origins: str = ""

    database_url: str = ""
    db_pool_size: int = Field(default=10, ge=1, le=200)
    db_max_overflow: int = Field(default=10, ge=0, le=200)
    db_pool_timeout: int = Field(default=15, ge=1, le=60)
    use_pgbouncer: bool = False

    redis_url: str = ""
    queue_backend: Literal["arq", "memory"] = "arq"
    rate_limit_per_ip_per_min: int = Field(default=120, ge=1)
    rate_limit_upload_per_min: int = Field(default=15, ge=1)

    storage_backend: Literal["s3", "supabase", "local_memory"] = "local_memory"
    s3_endpoint_url: str = ""
    s3_region: str = "auto"
    s3_bucket: str = "medrecon-artifacts"
    s3_access_key: str = ""
    s3_secret_key: SecretStr = SecretStr("")
    supabase_url: str = ""
    supabase_service_key: SecretStr = SecretStr("")
    artifact_ttl_hours: int = Field(default=24, ge=1, le=720)
    presigned_url_ttl_seconds: int = Field(default=120, ge=30, le=900)
    ephemeral_ttl_seconds: int = Field(default=900, ge=60, le=86400)

    aes_master_key_b64: SecretStr = SecretStr("")
    metrics_auth_token: SecretStr = SecretStr("")
    jwt_ed25519_private_key_pem: SecretStr = SecretStr("")
    jwt_ed25519_public_key_pem: str = ""
    jwt_access_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    jwt_refresh_ttl_seconds: int = Field(default=604800, ge=3600, le=2592000)
    cookie_samesite: Literal["strict", "lax", "none"] = "strict"

    extraction_provider: Literal["gemini", "replay"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model_name: str = "gemini-3.5-flash"
    gemini_max_concurrent_chunks: int = Field(default=4, ge=1, le=16)
    gemini_chunk_page_size: int = Field(default=2, ge=1, le=5)
    gemini_request_timeout_seconds: float = Field(default=35.0, gt=1.0, le=120.0)
    gemini_rate_limit_rps: float = Field(default=10.0, gt=0.1, le=200.0)
    gemini_circuit_breaker_threshold: int = Field(default=5, ge=1, le=50)
    gemini_circuit_breaker_reset_seconds: float = Field(default=30.0, gt=1.0, le=300.0)

    enable_header_pii_masking: bool = True
    max_upload_pages: int = Field(default=20, ge=1, le=50)
    max_upload_bytes_per_file: int = Field(default=15 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)
    max_image_pixels: int = Field(default=25_000_000, ge=100_000, le=100_000_000)
    min_ocr_blur_laplacian_score: float = Field(default=80.0, ge=0.0, le=5000.0)
    min_extraction_confidence: float = Field(default=0.72, ge=0.0, le=1.0)
    rapidfuzz_match_threshold: int = Field(default=82, ge=50, le=100)

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allowed_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def normalize_and_validate(self) -> "Settings":
        # Normalize Railway/Neon/Supabase postgresql:// DSNs to SQLAlchemy asyncpg driver.
        if self.database_url.startswith("postgres://"):
            self.database_url = "postgresql+asyncpg://" + self.database_url.removeprefix(
                "postgres://"
            )
        elif self.database_url.startswith("postgresql://"):
            self.database_url = "postgresql+asyncpg://" + self.database_url.removeprefix(
                "postgresql://"
            )

        if self.deploy_profile == "free_single_node":
            self.web_concurrency = 1
            if not self.redis_url:
                self.queue_backend = "memory"

        if self.app_env != "production":
            if not self.database_url:
                self.database_url = "sqlite+aiosqlite:///./medrecon_dev.db"
            if not self.cors_allowed_origins:
                self.cors_allowed_origins = "http://localhost:3000,http://127.0.0.1:3000"
            if not self.redis_url and self.queue_backend == "arq":
                self.redis_url = "redis://localhost:6379/0"
            return self

        missing: list[str] = []
        if self.debug:
            missing.append("DEBUG must be false in production")
        if not self.database_url.startswith("postgresql+asyncpg://"):
            missing.append("DATABASE_URL must use postgresql+asyncpg in production")

        if self.deploy_profile == "enterprise":
            if self.queue_backend != "arq":
                missing.append("QUEUE_BACKEND must be arq in production")
            if not self.redis_url:
                missing.append("REDIS_URL must be set in production")

        if self.redis_url and not (
            self.redis_url.startswith("rediss://")
            or ".railway.internal" in self.redis_url
            or self.redis_url.startswith("redis://redis:")
        ):
            missing.append(
                "REDIS_URL must use rediss:// TLS or private internal networking in production"
            )

        if self.storage_backend not in {"s3", "supabase"}:
            missing.append("STORAGE_BACKEND must be s3 or supabase in production")
        elif self.storage_backend == "s3":
            if not self.s3_access_key or not self.s3_secret_key.get_secret_value():
                missing.append("S3 credentials must be set in production")
            if self.s3_endpoint_url and not (
                self.s3_endpoint_url.startswith("https://")
                or ".railway.internal" in self.s3_endpoint_url
            ):
                missing.append("S3_ENDPOINT_URL must use HTTPS in production")
        elif self.storage_backend == "supabase":
            if not self.supabase_url.startswith("https://"):
                missing.append("SUPABASE_URL must use HTTPS in production")
            if not self.supabase_service_key.get_secret_value():
                missing.append("SUPABASE_SERVICE_KEY must be set for supabase storage")

        if not self.aes_master_key_b64.get_secret_value():
            missing.append("AES_MASTER_KEY_B64 must be set in production")
        if (
            not self.jwt_ed25519_private_key_pem.get_secret_value()
            or not self.jwt_ed25519_public_key_pem
        ):
            missing.append("Ed25519 JWT keys must be set in production")
        if self.extraction_provider != "gemini" or not self.gemini_api_key.get_secret_value():
            missing.append(
                "EXTRACTION_PROVIDER=gemini and GEMINI_API_KEY are required in production"
            )

        origins = self.cors_origins_list
        if not origins:
            missing.append("CORS_ALLOWED_ORIGINS must be explicitly configured in production")
        if "*" in origins:
            missing.append("Wildcard CORS origins are disallowed in production")
        for origin in origins:
            if not origin.startswith("https://"):
                missing.append(f"CORS origin '{origin}' must use https:// in production")

        for label, val in (
            ("DATABASE_URL", self.database_url),
            ("REDIS_URL", self.redis_url),
            ("S3_ENDPOINT_URL", self.s3_endpoint_url),
            ("CORS_ALLOWED_ORIGINS", self.cors_allowed_origins),
        ):
            if any(tok in val.lower() for tok in _LOCAL_HOST_TOKENS):
                missing.append(f"{label} cannot contain local loopback addresses in production")

        if missing:
            raise ValueError("Invalid production configuration: " + "; ".join(missing))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
