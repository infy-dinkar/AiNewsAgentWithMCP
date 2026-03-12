"""
core/text_utils.py
──────────────────
Text normalisation helpers used across the pipeline.
"""

import re
import unicodedata


def normalise_title(title: str) -> str:
    """
    Return a normalised (lowercase, stripped, de-punctuated) title
    suitable for hashing and fuzzy deduplication.
    """
    if not title:
        return ""
    # Lowercase and unicode normalise
    text = unicodedata.normalize("NFKD", title.lower().strip())
    # Remove punctuation except hyphens
    text = re.sub(r"[^\w\s\-]", "", text)
    # Collapse whitespace
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_html(raw_html: str) -> str:
    """Strip HTML tags from a string."""
    clean = re.sub(r"<[^>]+>", " ", raw_html)
    clean = re.sub(r"&[a-z]+;", " ", clean)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean


def truncate_text(text: str, max_chars: int = 4000) -> str:
    """Truncate text to max_chars, cutting at a word boundary."""
    if len(text) <= max_chars:
        return text
    truncated = text[:max_chars]
    last_space = truncated.rfind(" ")
    if last_space > max_chars * 0.8:
        truncated = truncated[:last_space]
    return truncated + "…"


def extract_sentences(text: str, max_sentences: int = 5) -> str:
    """Return the first N sentences of a text block."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(sentences[:max_sentences])


def is_valid_article_text(text: str, min_length: int = 150) -> bool:
    """Return True if the text looks like a real article body."""
    if not text or len(text.strip()) < min_length:
        return False
    # Reject if mostly numbers/special chars
    alpha_ratio = sum(c.isalpha() for c in text) / max(len(text), 1)
    return alpha_ratio > 0.4


def sanitise_filename(text: str, max_len: int = 50) -> str:
    """Convert text to a safe filename fragment."""
    text = re.sub(r"[^\w\s\-]", "", text.lower())
    text = re.sub(r"\s+", "_", text).strip("_")
    return text[:max_len]
