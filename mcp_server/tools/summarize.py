"""
mcp_server/tools/summarize.py
─────────────────────────────
LLM-powered article summarisation tool.
Returns a 2-3 sentence financial summary of the article.
"""

from typing import Any

from core.llm_client import ask_llm
from core.logger import get_logger
from core.text_utils import truncate_text

log = get_logger("summarize")

_SYSTEM_PROMPT = """You are a senior financial news analyst. Your job is to write concise, accurate, \
and professional summaries of financial news articles. \
Write in plain English. Be factual and objective. Never invent facts."""

_SUMMARY_TEMPLATE = """Summarise the following financial news article in 2-3 sentences.
Focus on: key event, companies/markets involved, financial impact or numbers if mentioned.
Do NOT include opinions or speculation.

Article title: {title}

Article text:
{text}

Summary:"""


def summarize_article(article: dict[str, Any]) -> str:
    """
    Generate a 2-3 sentence financial summary for an article.

    Args:
        article: Cleaned article dict with 'title' and 'article_text' fields.

    Returns:
        Summary string.

    Raises:
        Exception if LLM call fails.
    """
    title = article.get("title", "")
    text = article.get("article_text", "") or article.get("snippet", "")

    if not text.strip():
        raise ValueError("Article has no text to summarise")

    # Truncate to avoid exceeding token limits
    text = truncate_text(text, max_chars=3500)

    prompt = _SUMMARY_TEMPLATE.format(title=title, text=text)
    log.info(f"Summarising: {title[:60]}")

    summary = ask_llm(
        user_prompt=prompt,
        system_prompt=_SYSTEM_PROMPT,
        max_tokens=256,
    )

    if not summary or len(summary.strip()) < 20:
        raise ValueError(f"LLM returned an empty/short summary for: {title}")

    log.info(f"Summary generated ({len(summary)} chars)")
    return summary.strip()
