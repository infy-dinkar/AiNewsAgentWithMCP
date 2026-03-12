"""
mcp_server/tools/pipeline.py
─────────────────────────────
Full pipeline orchestration tool.

run_full_pipeline() calls all other tools in sequence:
  scrape → clean → dedup/filter → [per article: summarize → headline
  → build_image_prompt → generate_image → save_news_package
  → mark_article_processed]

Designed to be robust: if a single article fails at any LLM/image step,
the pipeline logs the error and continues with the next article.
"""

from typing import Any

import core.config as cfg
from core.logger import get_logger
from core.state_manager import init_db, mark_processed
from core.utils import now_iso

# Import tool functions
from mcp_server.tools.scrape import scrape_finance_news
from mcp_server.tools.clean import clean_articles
from mcp_server.tools.dedup import filter_new_articles
from mcp_server.tools.summarize import summarize_article
from mcp_server.tools.headline import generate_headline
from mcp_server.tools.image_prompt import build_image_prompt
from mcp_server.tools.image_gen import generate_image
from mcp_server.tools.storage import save_news_package

log = get_logger("pipeline")


def _process_single_article(
    article: dict[str, Any],
    article_index: int,
    dry_run: bool = False,
    output_image_dir: str | None = None,
) -> dict[str, Any]:
    """
    Run the full per-article processing chain.
    Returns a result dict with status and metadata.
    """
    title = article.get("title", "N/A")
    url = article.get("url", "")
    log.info(f"[{article_index}] Processing: {title[:70]}")

    result: dict[str, Any] = {
        "index": article_index,
        "title": title,
        "url": url,
        "status": "pending",
        "output_dir": None,
        "error": None,
    }

    if dry_run:
        log.info(f"[{article_index}] DRY RUN — skipping LLM/image steps")
        result["status"] = "dry_run"
        return result

    try:
        # ── Step 1: Summarise ────────────────────────────────────────────
        summary = summarize_article(article)

        # ── Step 2: Generate headline ────────────────────────────────────
        headline = generate_headline(summary)

        # ── Step 3: Build image prompt ────────────────────────────────────
        img_prompt = build_image_prompt(
            headline=headline,
            source=article.get("source", ""),
        )

        # ── Step 4: Generate image ────────────────────────────────────────
        from pathlib import Path
        import core.config as _cfg

        # Determine output image path within today's outputs
        from core.utils import today_str
        today = today_str()
        img_dir = _cfg.OUTPUT_DIR / today / f"article_{article_index:03d}"
        img_dir.mkdir(parents=True, exist_ok=True)
        img_out_path = str(img_dir / "image.png")

        img_path = generate_image(
            prompt=img_prompt,
            headline=headline,
            source=article.get("source", ""),
            output_path=img_out_path,
        )

        # ── Step 5: Save package ──────────────────────────────────────────
        output_dir = save_news_package(
            raw_article=article,
            cleaned_article=article,
            summary=summary,
            headline=headline,
            image_prompt=img_prompt,
            image_path=img_path,
        )

        # ── Step 6: Mark as processed ─────────────────────────────────────
        mark_processed(
            url=url,
            url_hash=article.get("url_hash", ""),
            title=title,
            title_hash=article.get("title_hash", ""),
            content_hash=article.get("content_hash", ""),
            source=article.get("source", ""),
            headline=headline,
            summary=summary[:500],
            output_dir=output_dir,
        )

        result["status"] = "success"
        result["output_dir"] = output_dir
        result["headline"] = headline
        result["summary"] = summary
        log.info(f"[{article_index}] ✓ Done → {output_dir}")

    except Exception as e:
        result["status"] = "failed"
        result["error"] = str(e)
        log.error(f"[{article_index}] ✗ Failed ({type(e).__name__}): {e}")

    return result


def run_full_pipeline(
    sources: list[str] | None = None,
    max_articles: int | None = None,
    dry_run: bool | None = None,
) -> dict[str, Any]:
    """
    Orchestrate the complete Finance Visual News Agent pipeline.

    Args:
        sources:      List of source IDs to scrape. Defaults to ENABLED_SOURCES.
        max_articles: Maximum articles to process. Defaults to MAX_ARTICLES_PER_RUN.
        dry_run:      If True, scrape only — no LLM or image calls.

    Returns:
        Summary dict with pipeline statistics and per-article results.
    """
    _dry_run = dry_run if dry_run is not None else cfg.DRY_RUN
    _max = max_articles or cfg.MAX_ARTICLES_PER_RUN

    log.info("=" * 60)
    log.info("Finance Visual News Agent — Pipeline Starting")
    log.info(f"  Mode: {'DRY RUN' if _dry_run else 'FULL'}")
    log.info(f"  Max articles: {_max}")
    log.info(f"  Sources: {sources or cfg.ENABLED_SOURCES}")
    log.info("=" * 60)

    # Ensure DB is initialised
    init_db()

    pipeline_start = now_iso()
    results: list[dict] = []

    # ── Phase 1: Scrape ───────────────────────────────────────────────────────
    log.info("Phase 1: Scraping news sources…")
    try:
        raw_articles = scrape_finance_news(sources=sources)
    except Exception as e:
        log.error(f"Scraping failed: {e}")
        return {
            "status": "failed",
            "error": f"Scraping failed: {e}",
            "started_at": pipeline_start,
        }

    if not raw_articles:
        log.warning("No articles scraped. Exiting pipeline.")
        return {
            "status": "completed",
            "scraped": 0,
            "processed": 0,
            "results": [],
            "started_at": pipeline_start,
            "finished_at": now_iso(),
        }

    # ── Phase 2: Clean ────────────────────────────────────────────────────────
    log.info(f"Phase 2: Cleaning {len(raw_articles)} raw articles…")
    try:
        cleaned = clean_articles(raw_articles)
    except Exception as e:
        log.error(f"Cleaning failed: {e}")
        cleaned = raw_articles  # proceed with raw if clean fails

    # ── Phase 3: Deduplicate & Filter ─────────────────────────────────────────
    log.info(f"Phase 3: Deduplicating {len(cleaned)} cleaned articles…")
    try:
        unique_articles = filter_new_articles(cleaned, max_articles=_max)
    except Exception as e:
        log.error(f"Deduplication failed: {e}")
        unique_articles = cleaned[:_max]

    if not unique_articles:
        log.info("No new articles to process after deduplication.")
        return {
            "status": "completed",
            "scraped": len(raw_articles),
            "cleaned": len(cleaned),
            "new_articles": 0,
            "processed": 0,
            "results": [],
            "started_at": pipeline_start,
            "finished_at": now_iso(),
        }

    log.info(f"Processing {len(unique_articles)} new unique articles…")

    # ── Phase 4: Per-article processing ───────────────────────────────────────
    for i, article in enumerate(unique_articles, start=1):
        result = _process_single_article(
            article=article,
            article_index=i,
            dry_run=_dry_run,
        )
        results.append(result)

    # ── Summary ───────────────────────────────────────────────────────────────
    success = sum(1 for r in results if r["status"] == "success")
    failed = sum(1 for r in results if r["status"] == "failed")
    dry_run_count = sum(1 for r in results if r["status"] == "dry_run")

    summary = {
        "status": "completed",
        "scraped": len(raw_articles),
        "cleaned": len(cleaned),
        "new_articles": len(unique_articles),
        "processed_successfully": success,
        "failed": failed,
        "dry_run": dry_run_count,
        "started_at": pipeline_start,
        "finished_at": now_iso(),
        "results": results,
    }

    log.info("=" * 60)
    log.info(f"Pipeline complete: {success} success, {failed} failed, {dry_run_count} dry-run")
    log.info("=" * 60)

    return summary
