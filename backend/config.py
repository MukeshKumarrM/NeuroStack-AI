from pydantic_settings import BaseSettings
from typing import List
import os


class Settings(BaseSettings):
    APP_NAME: str = "NeuroStack AI"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production-use-256bit-random-string"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24  # 24 hours
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30

    DATABASE_URL: str = "postgresql://neurostack:neurostack@localhost:5432/neurostack_db"

    REDIS_URL: str = "redis://localhost:6379"

    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "neurostack"
    MINIO_SECURE: bool = False

    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GITHUB_CLIENT_ID: str = ""
    GITHUB_CLIENT_SECRET: str = ""
    MICROSOFT_CLIENT_ID: str = ""
    MICROSOFT_CLIENT_SECRET: str = ""
    MICROSOFT_TENANT_ID: str = "common"

    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    FROM_EMAIL: str = "noreply@neurostack.ai"

    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "https://neurostack.ai",
    ]

    QDRANT_HOST: str = "localhost"
    QDRANT_PORT: int = 6333

    FRONTEND_URL: str = "http://localhost:3000"
    MAX_UPLOAD_SIZE_MB: int = 500
    MODEL_STORAGE_PATH: str = "/app/models"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
# Patched additions - append to Settings class via monkey-patch
