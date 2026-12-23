"""Application configuration validated with Pydantic."""

from functools import lru_cache
import os
from pathlib import Path

from pydantic import BaseModel, Field, field_validator


DEFAULT_CORS_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

DEFAULT_ALLOWED_SCRAPE_DOMAINS = [
    "gutenberg.org",
    "www.gutenberg.org",
]

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "webnovel_reader.db"


class Settings(BaseModel):
    """Runtime settings for the local-first WebNovel Reader API."""

    app_name: str = Field(default="WebNovel Reader API")
    app_version: str = Field(default="0.1.0")
    environment: str = Field(default="development")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: list[str] = Field(default_factory=lambda: list(DEFAULT_CORS_ORIGINS))
    debug: bool = Field(default=False)

    # SQLite & caching settings
    database_url: str = Field(default=f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")
    cache_ttl_hours: int = Field(default=168, ge=0, le=8760)  # Default: 7 days

    # Outbound HTTP scraping security limits
    allowed_scrape_domains: list[str] = Field(
        default_factory=lambda: list(DEFAULT_ALLOWED_SCRAPE_DOMAINS)
    )
    http_connect_timeout_seconds: float = Field(default=5.0, gt=0, le=30.0)
    http_read_timeout_seconds: float = Field(default=15.0, gt=0, le=60.0)
    max_redirects: int = Field(default=5, ge=0, le=10)
    max_response_bytes: int = Field(default=5 * 1024 * 1024, ge=1024, le=20 * 1024 * 1024)
    scraper_user_agent: str = Field(
        default="WebNovelReader/0.1 (local personal reader)"
    )

    @field_validator("cors_origins")
    @classmethod
    def reject_wildcard_cors(cls, value: list[str]) -> list[str]:
        cleaned = [origin.strip() for origin in value if origin.strip()]
        if not cleaned:
            raise ValueError("cors_origins must contain at least one explicit origin.")
        if "*" in cleaned:
            raise ValueError("Wildcard CORS origin '*' is not permitted.")
        return cleaned

    @field_validator("allowed_scrape_domains")
    @classmethod
    def normalize_domains(cls, value: list[str]) -> list[str]:
        cleaned = [domain.strip().lower().rstrip(".") for domain in value if domain.strip()]
        if "*" in cleaned:
            raise ValueError("Wildcard scrape domain '*' is not permitted.")
        return cleaned


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_csv(raw: str | None, default: list[str]) -> list[str]:
    if not raw:
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from environment variables."""
    return Settings(
        app_name=os.getenv("APP_NAME", "WebNovel Reader API"),
        app_version=os.getenv("APP_VERSION", "0.1.0"),
        environment=os.getenv("ENVIRONMENT", "development"),
        host=os.getenv("BACKEND_HOST", "127.0.0.1"),
        port=int(os.getenv("BACKEND_PORT", "8000")),
        cors_origins=_parse_csv(os.getenv("CORS_ORIGINS"), DEFAULT_CORS_ORIGINS),
        debug=_parse_bool(os.getenv("DEBUG"), default=False),
        database_url=os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"),
        cache_ttl_hours=int(os.getenv("CACHE_TTL_HOURS", "168")),
        allowed_scrape_domains=_parse_csv(
            os.getenv("ALLOWED_SCRAPE_DOMAINS"), DEFAULT_ALLOWED_SCRAPE_DOMAINS
        ),
        http_connect_timeout_seconds=float(os.getenv("HTTP_CONNECT_TIMEOUT_SECONDS", "5.0")),
        http_read_timeout_seconds=float(os.getenv("HTTP_READ_TIMEOUT_SECONDS", "15.0")),
        max_redirects=int(os.getenv("MAX_REDIRECTS", "5")),
        max_response_bytes=int(os.getenv("MAX_RESPONSE_BYTES", str(5 * 1024 * 1024))),
    )
