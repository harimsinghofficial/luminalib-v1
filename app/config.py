"""Application configuration loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Central configuration — every value is injectable via .env or env vars."""

    # ── Database ──────────────────────────────────────────────────────
    database_url: str = (
        "postgresql+asyncpg://luminalib:luminalib_secret@db:5432/luminalib"
    )

    # ── JWT ────────────────────────────────────────────────────────────
    jwt_secret_key: str = "change-me-to-a-random-secret-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60

    # ── Storage ───────────────────────────────────────────────────────
    storage_backend: str = "local"  # "local" | "s3"
    local_storage_path: str = "/app/storage/books"

    # S3 / MinIO
    s3_endpoint_url: str = "http://minio:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket_name: str = "luminalib-books"
    s3_region: str = "us-east-1"

    # ── LLM ───────────────────────────────────────────────────────────
    llm_backend: str = "ollama"  # "ollama" | "openai"
    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3"

    openai_api_key: str = "sk-your-key-here"
    openai_model: str = "gpt-4o-mini"

    # ── App ───────────────────────────────────────────────────────────
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "info"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
