"""
Multimodal Document Intake - Configuration Module
Centralized settings management using pydantic-settings.
"""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── App ──────────────────────────────────────────
    app_name: str = "MultimodalDocIntake"
    app_env: str = "development"
    debug: bool = True
    secret_key: str = "change-me-in-production"
    api_v1_prefix: str = "/api/v1"

    # ── PostgreSQL ───────────────────────────────────
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "mdi_user"
    postgres_password: str = "mdi_secret_password"
    postgres_db: str = "multimodal_doc_intake"
    database_url: str = "postgresql+asyncpg://mdi_user:mdi_secret_password@localhost:5432/multimodal_doc_intake"
    database_url_sync: str = "postgresql+psycopg2://mdi_user:mdi_secret_password@localhost:5432/multimodal_doc_intake"

    # ── Redis / Celery ───────────────────────────────
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # ── AWS S3 ───────────────────────────────────────
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_region: str = "us-east-1"
    s3_bucket_name: str = "multimodal-doc-intake"
    s3_endpoint_url: Optional[str] = None  # For MinIO/localstack

    # ── OpenTelemetry ────────────────────────────────
    otel_service_name: str = "multimodal-doc-intake"
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"

    # ── JWT Auth ─────────────────────────────────────
    jwt_secret_key: str = "change-me-jwt-secret-key"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # ── Frontend ─────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # ── Extraction Model ─────────────────────────────
    openai_api_key: Optional[str] = None
    extraction_model: str = "gpt-4o"
    extraction_enabled: bool = True
    confidence_threshold: float = 0.85  # Below this triggers human review

    # ── OCR ──────────────────────────────────────────
    tesseract_lang: str = "eng"
    ocr_dpi: int = 300

    # ── Upload Limits ────────────────────────────────
    max_upload_size_mb: int = 50
    allowed_extensions: list[str] = [".pdf", ".png", ".jpg", ".jpeg", ".tiff", ".tif"]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
