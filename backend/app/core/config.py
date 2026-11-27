import os
from pathlib import Path
from typing import List
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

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

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        """Fail fast if a weak/default SECRET_KEY is used outside automated tests."""
        testing_flag = (os.getenv("TESTING") if "TESTING" in os.environ else self.TESTING).strip()
        if testing_flag != "1":
            secret = (self.SECRET_KEY or "").strip()
            if secret.lower() in _WEAK_SECRET_KEYS or len(secret) < 32:
                raise ValueError(
                    "Insecure SECRET_KEY is forbidden when TESTING != '1'. "
                    "Set a strong random SECRET_KEY (>= 32 characters) in backend/.env."
                )
        return self

    def get_cors_origins(self) -> List[str]:
        """Parse comma-separated CORS_ORIGINS into a normalized list."""
        origins = [item.strip() for item in (self.CORS_ORIGINS or "").split(",") if item.strip()]
        return origins or ["http://localhost:5173", "http://127.0.0.1:5173"]
    
    # Database
    # Defaults to SQLite if PostgreSQL is not specified
    DATABASE_URL: str = "sqlite:///./jobagent.db"
    
    # File Storage
    STORAGE_DIR: str = str(Path(__file__).resolve().parent.parent.parent / "storage")
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: list[str] = [".pdf", ".docx"]
    
    # Job Provider Integration Settings
    JOB_PROVIDER_API_KEY: str = ""
    JOB_PROVIDER_BASE_URL: str = "https://jsearch.p.rapidapi.com"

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
    LLM_PROVIDER: str = "gemini"
    LLM_MODEL: str = ""
    LLM_TEMPERATURE: float = 0.1
    LLM_TIMEOUT: int = 60
    LLM_MAX_RETRIES: int = 3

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
