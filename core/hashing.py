"""
core/hashing.py
───────────────
Hashing utilities for article deduplication.
"""

import hashlib
import re


def md5_hash(text: str) -> str:
    """Return MD5 hex digest of a string."""
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def sha256_hash(text: str) -> str:
    """Return SHA-256 hex digest of a string."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def url_hash(url: str) -> str:
    """Normalise and hash a URL for deduplication."""
    # Strip query params and fragments for canonical URL
    url = url.strip().lower()
    url = re.sub(r"[?#].*$", "", url)
    url = url.rstrip("/")
    return md5_hash(url)


def content_hash(text: str) -> str:
    """Hash the meaningful content of an article body."""
    # Remove whitespace runs so minor formatting differences don't
    # produce different hashes for identical content
    normalised = re.sub(r"\s+", " ", text.strip().lower())
    return sha256_hash(normalised)


def title_hash(title: str) -> str:
    """Hash a normalised article title."""
    from core.text_utils import normalise_title
    return md5_hash(normalise_title(title))
