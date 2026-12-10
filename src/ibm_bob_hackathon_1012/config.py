"""
Application configuration — loaded from .env via pydantic-settings.

Usage:
    from ibm_bob_hackathon_1012.config import settings

    db_path  = settings.db_path
    model    = settings.llm_model   # e.g. "groq/llama-3.3-70b-versatile"

To switch LLM provider, change LLM_MODEL in .env — no code changes needed.
LangChain's init_chat_model resolves the provider from whichever API key env var is set.
Set API_KEY to your provider's key — LangChain will use it automatically.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    api_key: str = ""               # set API_KEY in .env — LangChain picks the provider automatically
    news_api_key: str = ""          # optional — HackerNews used as fallback
    db_path: str = "./data/trends.db"
    refresh_interval_hours: int = 6
    llm_model: str = "llama-3.3-70b-versatile"  # override via LLM_MODEL in .env


# Single shared instance — import this everywhere
settings = Settings()
