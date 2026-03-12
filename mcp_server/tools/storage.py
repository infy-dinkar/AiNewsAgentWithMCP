"""
mcp_server/tools/storage.py
────────────────────────────
Saves a complete article processing bundle to disk in a structured layout.

Output structure:
  outputs/
    YYYY-MM-DD/
      article_NNN/
        raw.json
        cleaned.json
        summary.txt
        headline.txt
        image_prompt.txt
        image.png       (moved/copied from temp path)
        metadata.json
"""

import json
import shutil
from pathlib import Path
from typing import Any, Optional

import core.config as cfg
from core.logger import get_logger
from core.utils import today_str, safe_write_json, safe_write_text, now_iso

log = get_logger("storage")


def _get_next_article_index(date_dir: Path) -> int:
    """Return the next available article_NNN index in the date directory."""
    if not date_dir.exists():
        return 1
    existing = sorted(
        [d for d in date_dir.iterdir() if d.is_dir() and d.name.startswith("article_")]
    )
    if not existing:
        return 1
    last_num = int(existing[-1].name.split("_")[-1])
    return last_num + 1


def save_news_package(
    raw_article: dict[str, Any],
    cleaned_article: dict[str, Any],
    summary: str,
    headline: str,
    image_prompt: str,
    image_path: Optional[str] = None,
) -> str:
    """
    Save all artefacts for one processed article to disk.

    Args:
        raw_article:     Original article dict from scraper.
        cleaned_article: Cleaned article dict.
        summary:         LLM-generated summary.
        headline:        LLM-generated headline.
        image_prompt:    Prompt used for image generation.
        image_path:      Absolute path to generated image (may be None).

    Returns:
        Absolute path string of the article's output directory.
    """
    today = today_str()
    date_dir = cfg.OUTPUT_DIR / today
    date_dir.mkdir(parents=True, exist_ok=True)

    idx = _get_next_article_index(date_dir)
    article_dir = date_dir / f"article_{idx:03d}"
    article_dir.mkdir(parents=True, exist_ok=True)

    log.info(f"Saving package → {article_dir}")

    # raw.json
    safe_write_json(article_dir / "raw.json", raw_article)

    # cleaned.json
    safe_write_json(article_dir / "cleaned.json", cleaned_article)

    # summary.txt
    safe_write_text(article_dir / "summary.txt", summary)

    # headline.txt
    safe_write_text(article_dir / "headline.txt", headline)

    # image_prompt.txt
    safe_write_text(article_dir / "image_prompt.txt", image_prompt)

    # image.png — copy from temp location if provided
    if image_path:
        src = Path(image_path)
        if src.exists():
            dest = article_dir / "image.png"
            if src != dest:
                shutil.copy2(src, dest)
            log.info(f"Image copied to {dest}")
        else:
            log.warning(f"Image file not found at {image_path}")

    # metadata.json
    metadata = {
        "article_index": idx,
        "date": today,
        "source": cleaned_article.get("source", ""),
        "source_id": cleaned_article.get("source_id", ""),
        "title": cleaned_article.get("title", ""),
        "url": cleaned_article.get("url", ""),
        "publish_date": cleaned_article.get("publish_date", ""),
        "url_hash": cleaned_article.get("url_hash", ""),
        "content_hash": cleaned_article.get("content_hash", ""),
        "title_hash": cleaned_article.get("title_hash", ""),
        "headline": headline,
        "summary_length": len(summary),
        "article_text_length": len(cleaned_article.get("article_text", "")),
        "has_image": image_path is not None,
        "processed_at": now_iso(),
        "output_dir": str(article_dir),
    }
    safe_write_json(article_dir / "metadata.json", metadata)

    return str(article_dir)
