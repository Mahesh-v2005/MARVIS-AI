"""MARVIS Core Configuration"""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """MARVIS application settings"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    DATABASE_URL: str = "sqlite:///./database/marvis.db"
    STORAGE_PATH: Path = BASE_DIR / "storage"
    VECTOR_DB_PATH: Path = BASE_DIR / "knowledge" / "vectors"
    SANDBOX_PATH: Path = BASE_DIR / "sandbox"
    PROJECTS_PATH: Path = BASE_DIR / "projects"
    
    # Security
    SECRET_KEY: str = secrets.token_urlsafe(32)
    JWT_SECRET: str = secrets.token_urlsafe(32)
    SESSION_TIMEOUT: int = 3600
    PASSWORD_MIN_LENGTH: int = 12
    MAX_LOGIN_ATTEMPTS: int = 5
    LOGIN_TIMEOUT: int = 300
    
    # AI Providers
    OLLAMA_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:7b"
    MODEL_TIMEOUT: int = 120
    
    OPENAI_API_KEY: str | None = None
    OPENAI_MODEL: str = "gpt-4"
    CLOUD_AI_ENABLED: bool = False
    
    # Vector Database
    VECTOR_DB_TYPE: Literal["chroma", "faiss"] = "chroma"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    
    # File Processing
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: set[str] = {
        ".txt", ".md", ".pdf", ".docx", ".xlsx", ".csv",
        ".json", ".xml", ".py", ".java", ".js", ".ts",
        ".html", ".css", ".sql", ".go", ".rs", ".kt"
    }
    
    # Sandbox
    SANDBOX_ENABLED: bool = True
    SANDBOX_TIMEOUT: int = 30
    SANDBOX_MEMORY_LIMIT: int = 512  # MB
    
    # Permissions
    AUTO_APPROVE_READ: bool = True
    AUTO_APPROVE_SAFE_COMMANDS: bool = True
    
    # Privacy
    LOCAL_ONLY_MODE: bool = False
    TELEMETRY_ENABLED: bool = False
    
    # Server
    HOST: str = "127.0.0.1"
    PORT: int = 8000
    DEBUG: bool = False
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://localhost:4173"
    ]
    
    # Agent Settings
    MAX_AGENT_ITERATIONS: int = 10
    AGENT_TIMEOUT: int = 300
    
    # Language Support
    SUPPORTED_LANGUAGES: list[str] = ["english", "tamil", "tanglish", "hindi"]
    DEFAULT_LANGUAGE: str = "english"
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Ensure directories exist
        for path in [self.STORAGE_PATH, self.VECTOR_DB_PATH, 
                    self.SANDBOX_PATH, self.PROJECTS_PATH]:
            path.mkdir(parents=True, exist_ok=True)


# Global settings instance
settings = Settings()
