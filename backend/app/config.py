"""Application configuration loaded from environment variables / .env."""
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "FrostCare"
    environment: str = "development"
    database_url: str = "sqlite:///./frostcare.db"

    # Session / cookie handling
    session_cookie_name: str = "frostcare_session"
    csrf_cookie_name: str = "frostcare_csrf"
    session_ttl_hours: int = 12
    cookie_secure: bool = False

    # CORS: explicit origins only
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    )

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value):
        """Accept a comma-separated list as well as a JSON array."""
        if isinstance(value, str) and not value.strip().startswith("["):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    # AI provider: auto | openai | anthropic | gemini | demo
    ai_provider: str = "auto"
    ai_api_key: str | None = None
    ai_model: str | None = None
    ai_base_url: str | None = None
    ai_timeout_seconds: float = 25.0

    # Weather provider: open-meteo | disabled
    weather_provider: str = "open-meteo"
    weather_timeout_seconds: float = 6.0

    # Login rate limiting
    login_rate_limit_window_minutes: int = 15
    login_rate_limit_max_attempts: int = 8

    seed_demo_data: bool = True
    testing: bool = False

    @property
    def ai_mode(self) -> str:
        """Return 'live' when a real provider key is configured, else 'demo'."""
        if self.ai_provider == "demo" or not self.ai_api_key:
            return "demo"
        return "live"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
