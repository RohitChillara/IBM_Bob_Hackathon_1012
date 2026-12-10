"""
LangChain extraction chain — converts raw article text into a structured ArticleInsight.

Pipeline:
    Article.raw_text
        │
        ▼
    ChatPromptTemplate  (system: role + JSON schema instruction)
        │
        ▼
    init_chat_model(settings.llm_model, temperature=0)
        │  response_format={"type": "json_object"}
        ▼
    PydanticOutputParser(pydantic_object=ArticleInsight)
        │
        ▼
    ArticleInsight (validated Pydantic object)

The LLM provider is resolved from settings.llm_model at startup — change LLM_MODEL
in .env to swap providers without touching this file.

If Pydantic validation fails (bad LLM output), the article is flagged and skipped —
it does not enter the database.
"""

from __future__ import annotations

import logging

from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

from ibm_bob_hackathon_1012.config import settings
from ibm_bob_hackathon_1012.models import Article, ArticleInsight, DOMAIN_SUBDOMAIN_MAP

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Output parser — validates the LLM JSON response against ArticleInsight
# ---------------------------------------------------------------------------

_parser = PydanticOutputParser(pydantic_object=ArticleInsight)

# ---------------------------------------------------------------------------
# Prompt template
# ---------------------------------------------------------------------------

_SYSTEM = """You are a research analyst specialising in Agentic AI.
Given an article, extract structured information and return it as a JSON object.

{format_instructions}

Rules:
- `topics` must be a non-empty list of values from the allowed TopicLabel set.
- `domain` must be one of the allowed DomainLabel values.
- `subdomain` must come from the sub-domain list for the chosen domain:
  {domain_subdomain_map}
- `sentiment` is a float in [-1.0, 1.0]: negative = critical/pessimistic, positive = optimistic/praising.
- `mentions` lists named entities (frameworks, organisations, researchers, concepts) found in the text.
- `metrics` lists any numeric claims with a name, numeric value, and unit.
- `summary` is 1-2 sentences (≤ 500 characters) capturing the article's main contribution.
- Respond with ONLY the JSON object — no extra text, no markdown fences."""

_HUMAN = "Article text:\n\n{raw_text}"

_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", _SYSTEM),
        ("human", _HUMAN),
    ]
)

# ---------------------------------------------------------------------------
# Chain — built lazily on first call so the API key is not required at import time
# ---------------------------------------------------------------------------

_chain = None

def _get_chain():
    global _chain
    if _chain is None:
        llm = init_chat_model(
            settings.llm_model,
            model_provider=settings.llm_provider,
            temperature=0,
            model_kwargs={"response_format": {"type": "json_object"}},
        )
        _chain = _prompt | llm | _parser
    return _chain

# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def extract_insight(article: Article) -> ArticleInsight | None:
    """
    Run the extraction chain on a single article.

    Returns the validated ArticleInsight, or None if the LLM output fails
    Pydantic validation (the article should be skipped / not persisted).
    """
    try:
        result: ArticleInsight = _get_chain().invoke(
            {
                "raw_text": article.raw_text,
                "format_instructions": _parser.get_format_instructions(),
                "domain_subdomain_map": DOMAIN_SUBDOMAIN_MAP,
            }
        )
        return result
    except Exception as exc:
        logger.warning(
            "Extraction failed for article %s (%s): %s",
            article.id,
            article.title[:80],
            exc,
        )
        return None
