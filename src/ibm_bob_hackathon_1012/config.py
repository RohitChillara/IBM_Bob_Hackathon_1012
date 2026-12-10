"""
Application configuration — loaded from .env via pydantic-settings.

Usage:
    from ibm_bob_hackathon_1012.config import settings

    api_key = settings.groq_api_key
    db_path = settings.db_path
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = ""
    news_api_key: str = ""          # optional — HackerNews used as fallback
    db_path: str = "./data/trends.db"
    refresh_interval_hours: int = 6


# Single shared instance — import this everywhere
settings = Settings()
