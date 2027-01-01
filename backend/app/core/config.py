from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Literal["development", "test", "production"] = "development"
    app_name: str = "MedRecon AI"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    database_url: str = "sqlite+aiosqlite:///./medrecon_dev.db"
    db_pool_size: int = Field(default=20, ge=1, le=200)
    db_max_overflow: int = Field(default=20, ge=0, le=200)

    redis_url: str = "redis://localhost:6379/0"
    queue_backend: Literal["arq", "memory"] = "arq"
    rate_limit_per_ip_per_min: int = Field(default=120, ge=1)
    rate_limit_upload_per_min: int = Field(default=15, ge=1)

    storage_backend: Literal["s3", "local_memory"] = "local_memory"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_region: str = "ap-south-1"
    s3_bucket: str = "medrecon-artifacts"
    s3_access_key: str = ""
    s3_secret_key: SecretStr = SecretStr("")
    artifact_ttl_hours: int = Field(default=24, ge=1, le=720)
    ephemeral_ttl_seconds: int = Field(default=900, ge=60, le=86400)

    aes_master_key_b64: SecretStr = SecretStr("")
    jwt_ed25519_private_key_pem: SecretStr = SecretStr("")
    jwt_ed25519_public_key_pem: str = ""
    jwt_access_ttl_seconds: int = Field(default=900, ge=60, le=3600)
    jwt_refresh_ttl_seconds: int = Field(default=604800, ge=3600, le=2592000)

    extraction_provider: Literal["gemini", "replay"] = "gemini"
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model_name: str = "gemini-2.5-flash"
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
    def validate_production_invariants(self) -> "Settings":
        if self.app_env != "production":
            return self

        missing: list[str] = []
        if not self.database_url.startswith("postgresql+asyncpg://"):
            missing.append("DATABASE_URL must use postgresql+asyncpg in production")
        if self.queue_backend != "arq":
            missing.append("QUEUE_BACKEND must be arq in production")
        if self.storage_backend != "s3":
            missing.append("STORAGE_BACKEND must be s3 in production")
        if not self.s3_access_key or not self.s3_secret_key.get_secret_value():
            missing.append("S3 credentials must be set in production")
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
        if "*" in self.cors_origins_list:
            missing.append("Wildcard CORS origins are disallowed in production")

        if missing:
            raise ValueError("Invalid production configuration: " + "; ".join(missing))
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
