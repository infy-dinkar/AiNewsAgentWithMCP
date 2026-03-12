"""
mcp_server/tools/headline.py
────────────────────────────
LLM-powered financial headline generator.

Produces a Reuters/Bloomberg-style professional headline
from an article summary.
"""

import re
from typing import Any

from core.llm_client import ask_llm
from core.logger import get_logger

log = get_logger("headline")

_SYSTEM_PROMPT = """You are a professional financial news headline writer for Reuters. \
Write concise, factual, and impactful headlines. \
Never use clickbait, never use quotation marks, output only the headline text."""

_HEADLINE_TEMPLATE = """Write a single professional financial news headline based on this summary.

Rules:
- 6 to 12 words maximum
- Reuters/Bloomberg style (factual, professional, no hype)
- No quotation marks around the headline
- No exclamation marks
- Use title case
- Output ONLY the headline — no explanations, no numbering

Summary:
{summary}

Headline:"""

# Patterns to strip if LLM adds them anyway
_CLEANUP_PATTERNS = [
    r'^["\'""'']+|["\'""'']+$',   # opening/closing quotes
    r'^Headline:\s*',               # "Headline:" prefix
    r'^\d+[\.\)]\s*',              # "1." or "1)" prefix
]


def _post_process(text: str) -> str:
    """Strip any formatting artefacts from LLM output."""
    text = text.strip()
    for pat in _CLEANUP_PATTERNS:
        text = re.sub(pat, "", text, flags=re.IGNORECASE).strip()
    # Ensure title case
    if text and not any(c.isupper() for c in text[1:]):
        text = text.title()
    return text


def generate_headline(summary: str) -> str:
    """
    Generate a professional finance headline from a summary.

    Args:
        summary: 2-3 sentence article summary.

    Returns:
        Headline string (6-12 words).

    Raises:
        ValueError if summary is empty.
        Exception on LLM failure.
    """
    if not summary or len(summary.strip()) < 20:
        raise ValueError("Summary too short to generate a headline")

    prompt = _HEADLINE_TEMPLATE.format(summary=summary.strip())
    log.info("Generating headline")

    raw = ask_llm(
        user_prompt=prompt,
        system_prompt=_SYSTEM_PROMPT,
        max_tokens=60,
    )

    headline = _post_process(raw)

    if not headline:
        raise ValueError("LLM returned empty headline")

    word_count = len(headline.split())
    if word_count < 3:
        raise ValueError(f"Generated headline too short: '{headline}' ({word_count} words)")

    log.info(f"Headline ({word_count}w): {headline}")
    return headline
