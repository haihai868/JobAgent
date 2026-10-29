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

    # LLM Settings
    LLM_PROVIDER: str = "mock"
    GEMINI_API_KEY: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# Ensure storage directory exists
os.makedirs(settings.STORAGE_DIR, exist_ok=True)
