"""Collectors package — one fetch_and_insert() per source."""
from ibm_bob_hackathon_1012.collectors import arxiv, news, hackernews

__all__ = ["arxiv", "news", "hackernews"]
