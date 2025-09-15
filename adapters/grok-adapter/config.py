"""
Configuration management for Grok Adapter
"""
import os
from typing import Optional
from pydantic_settings import BaseSettings

class GrokConfig(BaseSettings):
    """Grok Adapter Configuration"""
    
    # Service Configuration
    service_name: str = "grok-adapter"
    service_port: int = 8002
    debug: bool = False
    
    # Jubal Integration
    jubal_core_url: str = "http://jubal-core:8000"
    redis_url: str = "redis://jubal-redis:6379/0"
    
    # LLM Providers
    ollama_url: str = "http://host.docker.internal:11434"
    openrouter_api_key: str = ""
    openrouter_url: str = "https://openrouter.ai/api/v1"
    
    # Default Models
    default_model_provider: str = "local"  # "local" or "openrouter"
    default_local_model: str = "llama3.1:8b"
    default_openrouter_model: str = "openai/gpt-4o-mini"
    
    # Processing Configuration
    max_concurrent_jobs: int = 5
    default_temperature: float = 0.2
    default_max_tokens: int = 2000
    
    # File Management
    profiles_dir: str = "./profiles"
    watch_directories: list = []
    auto_process_new_files: bool = False
    
    # Logging
    log_level: str = "INFO"
    log_format: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    
    class Config:
        env_file = ".env"
        env_prefix = "GROK_"
        case_sensitive = False

# Global config instance
config = GrokConfig()

# Model provider validation
VALID_PROVIDERS = ["local", "openrouter"]
VALID_LOCAL_MODELS = [
    "llama3.1:8b", "llama3.1:7b", "llama3.1:13b", "llama3.1:70b",
    "mistral:7b", "mistral:latest",
    "codellama:7b", "codellama:13b",
    "phi3:mini", "phi3:medium"
]

VALID_OPENROUTER_MODELS = [
    "openai/gpt-4o", "openai/gpt-4o-mini", "openai/gpt-4-turbo",
    "anthropic/claude-3-sonnet", "anthropic/claude-3-haiku",
    "google/gemini-pro", "meta-llama/llama-3.1-8b-instruct",
    "mistralai/mistral-7b-instruct"
]

def validate_model_config(provider: str, model: str) -> bool:
    """Validate model configuration"""
    if provider not in VALID_PROVIDERS:
        return False
    
    if provider == "local":
        # For local models, we can't validate without checking Ollama
        # So we'll assume it's valid if it follows naming convention
        return True
    
    if provider == "openrouter":
        return model in VALID_OPENROUTER_MODELS
    
    return False

def get_default_model(provider: str) -> str:
    """Get default model for provider"""
    if provider == "local":
        return config.default_local_model
    elif provider == "openrouter":
        return config.default_openrouter_model
    else:
        return config.default_local_model