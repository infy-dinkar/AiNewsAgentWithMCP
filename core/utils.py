"""
core/utils.py
─────────────
General-purpose utilities for Finance Visual News Agent.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any


def now_iso() -> str:
    """Return the current UTC datetime as an ISO-8601 string."""
    return datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")


def today_str() -> str:
    """Return today's date as YYYY-MM-DD (UTC)."""
    return datetime.utcnow().strftime("%Y-%m-%d")


def safe_read_json(path: Path) -> dict | list | None:
    """Read and parse a JSON file; return None on any error."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def safe_write_json(path: Path, data: Any, indent: int = 2) -> bool:
    """Write data as JSON to path; return True on success."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=indent, ensure_ascii=False, default=str)
        return True
    except Exception:
        return False


def safe_write_text(path: Path, text: str) -> bool:
    """Write a text file; return True on success."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return True
    except Exception:
        return False


def article_output_dir(base_output: Path, article_index: int) -> Path:
    """Return the output directory for a single article (e.g. outputs/2024-01-15/article_001/)."""
    date_dir = base_output / today_str()
    article_dir = date_dir / f"article_{article_index:03d}"
    article_dir.mkdir(parents=True, exist_ok=True)
    return article_dir


def chunk_list(lst: list, size: int) -> list[list]:
    """Split a list into chunks of given size."""
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def extract_domain(url: str) -> str:
    """Extract just the domain from a URL string."""
    match = re.search(r"https?://(?:www\.)?([^/]+)", url)
    return match.group(1) if match else url
