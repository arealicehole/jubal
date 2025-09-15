"""
Configuration for Recall Adapter
"""
import os
from pydantic import BaseSettings

class Settings(BaseSettings):
    # Service configuration
    service_name: str = "recall-adapter"
    service_port: int = 8001
    service_version: str = "1.0.0"
    
    # External service URLs
    jubal_core_url: str = "http://jubal-core:8000"
    redis_url: str = "redis://jubal-redis:6379/0"
    
    # Recall service URL - configure based on deployment:
    # - Docker network: "http://recall:5000"
    # - Host machine: "http://host.docker.internal:5000"  
    # - External: "https://recall.example.com"
    recall_url: str = os.getenv("RECALL_URL", "http://host.docker.internal:5000")
    
    # For local development (outside Docker)
    redis_url_local: str = "redis://localhost:6379/0"
    recall_url_local: str = "http://localhost:5000"
    
    # Service behavior
    health_check_interval_ms: int = 5000
    transcription_timeout_seconds: int = 300  # 5 minutes
    poll_interval_seconds: int = 5
    max_poll_attempts: int = 60
    
    # Logging
    log_level: str = "INFO"
    
    class Config:
        env_file = ".env"
        env_prefix = "RECALL_ADAPTER_"

settings = Settings()