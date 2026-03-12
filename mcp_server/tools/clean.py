"""
mcp_server/tools/clean.py
─────────────────────────
Article cleaning and normalisation tool.

Accepts a raw article dict and returns a cleaned version.
"""

import re
from typing import Any

from core.logger import get_logger
from core.text_utils import clean_html, is_valid_article_text, truncate_text
import core.config as cfg

log = get_logger("clean")

# Boilerplate phrases to strip from article text
_BOILERPLATE_PATTERNS = [
    r"(?i)sign up for.*?newsletter[^\n]*",
    r"(?i)subscribe to.*?[^\n]*",
    r"(?i)read more:.*?[^\n]*",
    r"(?i)also read:.*?[^\n]*",
    r"(?i)click here.*?[^\n]*",
    r"(?i)follow us on.*?[^\n]*",
    r"(?i)advertisement\s*",
    r"(?i)sponsored content\s*",
    r"(?i)terms of (use|service).*?[^\n]*",
    r"(?i)privacy policy.*?[^\n]*",
    r"(?i)all rights reserved.*?[^\n]*",
    r"(?i)copyright ©.*?[^\n]*",
    r"\(Reuters\)\s*[-–]?\s*",  # Reuters dateline prefix
    r"\(Bloomberg\)\s*[-–]?\s*",
    r"Updated:?\s*\d{1,2}:\d{2}\s*(AM|PM)\s*(IST|EST|GMT)?\s*",
]


def _strip_boilerplate(text: str) -> str:
    """Remove common boilerplate patterns from article text."""
    for pattern in _BOILERPLATE_PATTERNS:
        text = re.sub(pattern, " ", text)
    return text


def _normalise_whitespace(text: str) -> str:
    """Collapse multiple spaces/newlines into single spaces."""
    text = re.sub(r"\n{3,}", "\n\n", text)   # max 2 newlines in a row
    text = re.sub(r"[ \t]{2,}", " ", text)   # collapse horizontal space
    return text.strip()


def _remove_urls(text: str) -> str:
    """Remove bare URLs from text."""
    return re.sub(r"https?://\S+", "", text)


def clean_article(article: dict[str, Any]) -> dict[str, Any]:
    """
    Clean a single raw article dict.

    Input keys expected: title, article_text, snippet, source, url, publish_date
    Returns a new dict with cleaned fields and an `is_valid` flag.
    """
    title = clean_html(article.get("title", "")).strip()
    raw_text = article.get("article_text", "") or article.get("snippet", "")
    raw_text = clean_html(raw_text)

    # Apply cleaning pipeline
    cleaned = _strip_boilerplate(raw_text)
    cleaned = _remove_urls(cleaned)
    cleaned = _normalise_whitespace(cleaned)
    cleaned = truncate_text(cleaned, max_chars=5000)

    is_valid = (
        bool(title)
        and is_valid_article_text(cleaned, min_length=cfg.MIN_ARTICLE_LENGTH)
    )

    return {
        "source_id": article.get("source_id", ""),
        "source": article.get("source", ""),
        "title": title,
        "url": article.get("url", ""),
        "publish_date": article.get("publish_date", ""),
        "snippet": article.get("snippet", "")[:500],
        "article_text": cleaned,
        "is_valid": is_valid,
        "char_count": len(cleaned),
    }


def clean_articles(articles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Clean a list of raw article dicts.

    Returns only articles that pass validity checks.
    """
    cleaned_articles = []
    skipped = 0

    for article in articles:
        try:
            cleaned = clean_article(article)
            if cleaned["is_valid"]:
                cleaned_articles.append(cleaned)
            else:
                skipped += 1
                log.debug(f"Skipped invalid article: {article.get('title', '')[:60]}")
        except Exception as e:
            log.warning(f"Error cleaning article: {e}")
            skipped += 1
            continue

    log.info(
        f"Cleaned articles: {len(cleaned_articles)} valid, {skipped} skipped"
    )
    return cleaned_articles
