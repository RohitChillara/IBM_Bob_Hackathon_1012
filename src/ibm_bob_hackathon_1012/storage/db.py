"""
DuckDB connection + insert helpers.
Owner: Rohit
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

import duckdb

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.models import Article
from ibm_bob_hackathon_1012.storage.schema import DDL


def get_connection() -> duckdb.DuckDBPyConnection:
    """Return a DuckDB connection to the configured database file."""
    db_path = Path(settings.db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(db_path))


def init_db() -> None:
    """Create all tables if they don't exist. Safe to call on every startup."""
    with get_connection() as conn:
        conn.execute(DDL)


def article_exists(url: str) -> bool:
    """Return True if an article with this URL is already in the database."""
    with get_connection() as conn:
        result = conn.execute(
            "SELECT COUNT(*) FROM articles WHERE url = ?", [url]
        ).fetchone()
        return result is not None and result[0] > 0


def insert_article(article: Article) -> None:
    """
    Persist a fully-extracted Article (with insight) to DuckDB.
    Skips insertion if the URL already exists (deduplication).
    Raises ValueError if article.insight is None.
    """
    if article_exists(article.url):
        return

    if article.insight is None:
        raise ValueError(f"Article '{article.title}' has no insight — run extraction first.")

    article_id = str(article.id)
    insight = article.insight

    with get_connection() as conn:
        # 1. Core article row
        conn.execute(
            """
            INSERT INTO articles (id, source, title, url, published_at, fetched_at, raw_text)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                article_id,
                article.source,
                article.title,
                article.url,
                article.published_at,
                article.fetched_at,
                article.raw_text,
            ],
        )

        # 2. Domain + subdomain + sentiment + summary
        conn.execute(
            "INSERT INTO article_insights (article_id, domain, subdomain, sentiment, summary) VALUES (?, ?, ?, ?, ?)",
            [article_id, insight.domain, insight.subdomain, insight.sentiment, insight.summary],
        )

        # 3. Topics — one row per topic label
        for topic in insight.topics:
            conn.execute(
                "INSERT OR IGNORE INTO article_topics (article_id, topic) VALUES (?, ?)",
                [article_id, topic],
            )

        # 4. Mentions — one row per named entity
        for mention in insight.mentions:
            conn.execute(
                "INSERT INTO mentions (id, article_id, entity, entity_type) VALUES (?, ?, ?, ?)",
                [str(uuid.uuid4()), article_id, mention.entity, mention.entity_type],
            )

        # 5. Metrics — one row per numeric claim
        for metric in insight.metrics:
            conn.execute(
                "INSERT INTO metrics (id, article_id, metric_name, value, unit) VALUES (?, ?, ?, ?, ?)",
                [str(uuid.uuid4()), article_id, metric.metric_name, metric.value, metric.unit],
            )
