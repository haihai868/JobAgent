import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Job Search & Career Assistant"
    API_V1_STR: str = "/api/v1"
    
    # JWT & Security
    SECRET_KEY: str = "secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 120
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Database
    # Defaults to SQLite if PostgreSQL is not specified
    DATABASE_URL: str = "sqlite:///./jobagent.db"
    
    # File Storage
    STORAGE_DIR: str = str(Path(__file__).resolve().parent.parent.parent / "storage")
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_EXTENSIONS: list[str] = [".pdf", ".docx"]
    
    # Job Provider Integration Settings (Placeholder)
    JOB_PROVIDER_API_KEY: str = ""
    JOB_PROVIDER_BASE_URL: str = "https://jsearch.p.rapidapi.com"

    # Lightcast Open Skills Free API Configuration (Optional for Live Sync)
    LIGHTCAST_CLIENT_ID: str = ""
    LIGHTCAST_CLIENT_SECRET: str = ""
    LIGHTCAST_AUTH_URL: str = "https://auth.emsicloud.com/connect/token"
    LIGHTCAST_API_BASE_URL: str = "https://emsiservices.com/skills/versions/latest"

    # LLM Provider Configuration (gemini, openai, openrouter, anthropic, groq, mistral, mock)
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

    model_config = SettingsConfigDict(
        env_file=str(Path(__file__).resolve().parent.parent.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Ensure storage directory exists
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
