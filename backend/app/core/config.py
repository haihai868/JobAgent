import logging
import os
from pathlib import Path
from typing import Any, List
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)
_BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
_WEAK_SECRET_KEYS = {"", "secret-key", "secret", "changeme", "dev-secret", "replace-me"}


class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Job Search & Career Assistant"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    TESTING: str = "0"

    # CORS & Rate Limiting
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_AUTH_PER_MINUTE: int = 20
    RATE_LIMIT_CHAT_PER_MINUTE: int = 30
    
    # JWT & Security
    SECRET_KEY: str = "secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Optional Initial Admin Bootstrap (disabled when TESTING=1)
    INITIAL_ADMIN_EMAIL: str = ""
    INITIAL_ADMIN_PASSWORD: str = ""
    INITIAL_ADMIN_FULL_NAME: str = "System Administrator"

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        """Fail fast on weak SECRET_KEY in production; warn only in development."""
        testing_flag = (os.getenv("TESTING") if "TESTING" in os.environ else self.TESTING).strip()
        env_name = (self.ENVIRONMENT or "development").strip().lower()
        if testing_flag != "1":
            secret = (self.SECRET_KEY or "").strip()
            if secret.lower() in _WEAK_SECRET_KEYS or len(secret) < 32:
                if env_name in {"production", "prod"}:
                    raise ValueError(
                        "Insecure SECRET_KEY is forbidden in production. "
                        "Set a strong random SECRET_KEY (>= 32 characters) in backend/.env."
                    )
                logger.warning(
                    "Using a weak/short SECRET_KEY in %s mode. Set a strong random key (>= 32 chars) before production.",
                    env_name,
                )
        return self

    def get_cors_origins(self) -> List[str]:
        """Parse comma-separated CORS_ORIGINS into a normalized list."""
        origins = [item.strip() for item in (self.CORS_ORIGINS or "").split(",") if item.strip()]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]
    
    # Database
    # Anchor SQLite DB inside backend/ so running from repo root or backend/ uses the same file
    DATABASE_URL: str = f"sqlite:///{(_BACKEND_DIR / 'jobagent.db').as_posix()}"

    # File Storage
    STORAGE_DIR: str = str(_BACKEND_DIR / "storage")
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: list[str] = [".pdf", ".docx"]

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def resolve_relative_sqlite_url(cls, value: Any) -> Any:
        if isinstance(value, str):
            trimmed = value.strip()
            if trimmed.startswith("sqlite:///./"):
                rel_part = trimmed[len("sqlite:///./"):]
                return f"sqlite:///{(_BACKEND_DIR / rel_part).as_posix()}"
            return trimmed
        return value

    @field_validator("STORAGE_DIR", mode="before")
    @classmethod
    def resolve_relative_storage_dir(cls, value: Any) -> Any:
        if isinstance(value, str):
            trimmed = value.strip()
            if trimmed:
                p = Path(trimmed)
                return str(p if p.is_absolute() else (_BACKEND_DIR / p).resolve())
        return value

    # Tavily Web Job Search Integration (IMP-09B)
    TAVILY_API_KEY: str = ""
    TAVILY_SEARCH_DEPTH: str = "advanced"
    TAVILY_MAX_RESULTS: int = 8
    WEB_JOB_CACHE_TTL_HOURS: int = 24

    # Lightcast Open Skills Free API Configuration (Optional for Live Sync)
    LIGHTCAST_CLIENT_ID: str = ""
    LIGHTCAST_CLIENT_SECRET: str = ""
    LIGHTCAST_AUTH_URL: str = "https://auth.emsicloud.com/connect/token"
    LIGHTCAST_API_BASE_URL: str = "https://emsiservices.com/skills/versions/latest"

    # LLM Provider Configuration (gemini, openai, openrouter, anthropic, groq, mistral, 9router, mock)
    LLM_PROVIDER: str = "9router"
    LLM_MODEL: str = ""
    LLM_TEMPERATURE: float = 0.1
    LLM_TIMEOUT: int = 25
    LLM_MAX_RETRIES: int = 1

    @field_validator("LLM_MODEL", mode="before")
    @classmethod
    def strip_llm_model(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    # Provider API Keys & Base URLs
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = ""
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    ANTHROPIC_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"
    MISTRAL_API_KEY: str = ""
    MISTRAL_BASE_URL: str = "https://api.mistral.ai/v1"
    NINEROUTER_API_KEY: str = ""
    NINEROUTER_BASE_URL: str = "http://localhost:20128/v1"
    NINEROUTER_MODEL: str = ""

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Ensure storage directory exists
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
