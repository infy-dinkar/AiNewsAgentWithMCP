"""
mcp_server/tools/dedup.py
─────────────────────────
Deduplication tool — filters articles that have already been processed
or are duplicates within the current batch.

Strategies used (in priority order):
1. Exact URL hash match (against state DB)
2. Content hash match (against state DB)
3. Title hash match (against state DB)
4. Fuzzy title similarity (within current batch, RapidFuzz)
"""

from typing import Any

from rapidfuzz import fuzz  # type: ignore

from core.hashing import url_hash, content_hash, title_hash as mk_title_hash
from core.logger import get_logger
from core.state_manager import get_all_processed_hashes

log = get_logger("dedup")

# Fuzzy title similarity threshold (0–100). Lower = stricter dedup.
FUZZY_TITLE_THRESHOLD = 85


def _compute_hashes(article: dict[str, Any]) -> dict[str, str]:
    """Compute deduplication hashes for an article."""
    return {
        "url_hash": url_hash(article.get("url", "")),
        "title_hash": mk_title_hash(article.get("title", "")),
        "content_hash": content_hash(article.get("article_text", "")),
    }


def deduplicate_articles(
    articles: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """
    Remove duplicates from article list using all deduplication strategies.

    Args:
        articles: Cleaned article dicts (output of clean_articles).

    Returns:
        Deduplicated list with hash fields added to each article.
    """
    # Load all processed hashes from persistent storage in one DB query
    processed = get_all_processed_hashes()
    seen_url_hashes: set[str] = set(processed["url_hashes"])
    seen_title_hashes: set[str] = set(processed["title_hashes"])
    seen_content_hashes: set[str] = set(processed["content_hashes"])

    # Also track what's seen within THIS batch (intra-batch dedup)
    batch_url_hashes: set[str] = set()
    batch_title_hashes: set[str] = set()
    batch_content_hashes: set[str] = set()
    batch_titles: list[str] = []  # for fuzzy comparison

    unique_articles: list[dict[str, Any]] = []
    total_dupes = 0

    for article in articles:
        hashes = _compute_hashes(article)
        uh = hashes["url_hash"]
        th = hashes["title_hash"]
        ch = hashes["content_hash"]
        title = article.get("title", "")

        # 1. URL hash check (DB + batch)
        if uh in seen_url_hashes or uh in batch_url_hashes:
            log.debug(f"Dedup [URL]: {title[:60]}")
            total_dupes += 1
            continue

        # 2. Content hash check (DB + batch)
        if ch and (ch in seen_content_hashes or ch in batch_content_hashes):
            log.debug(f"Dedup [Content]: {title[:60]}")
            total_dupes += 1
            continue

        # 3. Title hash check (DB + batch)
        if th and (th in seen_title_hashes or th in batch_title_hashes):
            log.debug(f"Dedup [Title]: {title[:60]}")
            total_dupes += 1
            continue

        # 4. Fuzzy title similarity within current batch
        is_fuzzy_dupe = False
        for seen_title in batch_titles:
            similarity = fuzz.token_sort_ratio(
                title.lower(), seen_title.lower()
            )
            if similarity >= FUZZY_TITLE_THRESHOLD:
                log.debug(
                    f"Dedup [Fuzzy {similarity:.0f}%]: '{title[:40]}' ≈ '{seen_title[:40]}'"
                )
                is_fuzzy_dupe = True
                break
        if is_fuzzy_dupe:
            total_dupes += 1
            continue

        # Passed all checks — keep article and track hashes
        article["url_hash"] = uh
        article["title_hash"] = th
        article["content_hash"] = ch

        batch_url_hashes.add(uh)
        batch_title_hashes.add(th)
        batch_content_hashes.add(ch)
        batch_titles.append(title)
        unique_articles.append(article)

    log.info(
        f"Deduplication: {len(unique_articles)} unique, {total_dupes} duplicates removed"
    )
    return unique_articles


def filter_new_articles(
    articles: list[dict[str, Any]],
    max_articles: int | None = None,
) -> list[dict[str, Any]]:
    """
    Final filter: limit to max_articles and ensure each has required fields.
    Wraps deduplicate_articles with a hard cap.
    """
    import core.config as cfg

    cap = max_articles or cfg.MAX_ARTICLES_PER_RUN
    unique = deduplicate_articles(articles)

    # Apply hard cap
    if len(unique) > cap:
        log.info(f"Capping articles from {len(unique)} to {cap}")
        unique = unique[:cap]

    return unique
