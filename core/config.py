"""
Configuration for Jubal Core
"""
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    # Service Info
    SERVICE_NAME: str = "jubal-core"
    VERSION: str = "0.1.0"
    DEBUG: bool = True
    
    # API Settings
    API_HOST: str = "0.0.0.0"
    API_PORT: int = 8000
    ALLOWED_ORIGINS: List[str] = ["*"]
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Database (PostgreSQL)
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/jubal"
    # For Docker: "postgresql://postgres:postgres@jubal-postgres:5432/jubal"
    
    # Service URLs (defaults for local dev)
    RECALL_URL: str = "http://localhost:8001"
    GROK_URL: str = "http://localhost:8002"
    
    # Security
    SECRET_KEY: str = "your-secret-key-change-in-production"
    API_KEY_HEADER: str = "X-API-Key"
    
    # Timeouts
    SERVICE_TIMEOUT: int = 30  # seconds
    PIPELINE_TIMEOUT: int = 300  # 5 minutes
    
    # Storage
    DATA_PATH: str = "./data"
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()