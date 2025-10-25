from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""

    # Application
    APP_NAME: str = "Cara Interview Project"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "postgresql://cara_user:cara_pass@localhost:5432/cara_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379"

    # Memcached
    MEMCACHED_HOST: str = "localhost"
    MEMCACHED_PORT: int = 11211

    # Cache TTL (seconds)
    CACHE_TTL: int = 300

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance"""
    return Settings()
