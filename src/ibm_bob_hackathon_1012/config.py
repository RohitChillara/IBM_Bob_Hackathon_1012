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

import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    groq_api_key: str = ""             # set GROQ_API_KEY in .env
    news_api_key: str = ""             # optional — HackerNews used as fallback
    db_path: str = "./data/trends.db"
    refresh_interval_hours: int = 6
    llm_model: str = "qwen/qwen3.8-27b"  # model id as Groq expects it; override via LLM_MODEL
    llm_provider: str = "groq"            # LangChain provider name; override via LLM_PROVIDER


# Single shared instance — import this everywhere
settings = Settings()

# Export keys into os.environ so LangChain's init_chat_model can find them.
# pydantic-settings reads .env into Python fields but does NOT set os.environ.
if settings.groq_api_key:
    os.environ.setdefault("GROQ_API_KEY", settings.groq_api_key)
