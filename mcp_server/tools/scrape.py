"""
mcp_server/tools/scrape.py
──────────────────────────
Scrapes finance articles from multiple RSS/web sources.

Returns a list of raw article dicts with fields:
  source, title, url, publish_date, article_text, snippet
"""

import re
import time
from datetime import datetime
from typing import Any

import feedparser  # type: ignore
import requests
from bs4 import BeautifulSoup

import core.config as cfg
from core.logger import get_logger
from core.text_utils import clean_html, is_valid_article_text

log = get_logger("scrape")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

# ── Source Config ─────────────────────────────────────────────────────────────

SOURCES: dict[str, dict] = {
    "yahoo_finance": {
        "name": "Yahoo Finance",
        "rss": "https://feeds.finance.yahoo.com/rss/2.0/headline?s=^GSPC&region=US&lang=en-US",
        "type": "rss",
    },
    "reuters": {
        "name": "Reuters Business",
        "rss": "https://feeds.reuters.com/reuters/businessNews",
        "type": "rss",
    },
    "economic_times": {
        "name": "Economic Times",
        "rss": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "type": "rss",
    },
    "moneycontrol": {
        "name": "MoneyControl",
        "rss": "https://www.moneycontrol.com/rss/latestnews.xml",
        "type": "rss",
    },
}


# ── Article Fetching ──────────────────────────────────────────────────────────

def _fetch_article_text(url: str, timeout: int = 10) -> str:
    """Download article page and extract body text."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Remove script / style / nav / header / footer noise
        for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
            tag.decompose()

        # Try common article body selectors
        for selector in [
            "article",
            '[class*="article-body"]',
            '[class*="story-body"]',
            '[class*="content-body"]',
            '[class*="post-body"]',
            "main",
        ]:
            container = soup.select_one(selector)
            if container:
                text = container.get_text(separator=" ", strip=True)
                if is_valid_article_text(text, min_length=cfg.MIN_ARTICLE_LENGTH):
                    return text

        # Fallback: full page text
        return soup.get_text(separator=" ", strip=True)
    except Exception as e:
        log.debug(f"Failed to fetch article text from {url}: {e}")
        return ""


def _parse_date(entry: Any) -> str:
    """Extract publish date from feedparser entry."""
    try:
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            return datetime(*entry.published_parsed[:6]).strftime("%Y-%m-%d %H:%M:%S")
        if hasattr(entry, "updated_parsed") and entry.updated_parsed:
            return datetime(*entry.updated_parsed[:6]).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")


def _scrape_rss(source_id: str, source_cfg: dict, max_items: int = 15) -> list[dict]:
    """Parse RSS feed and scrape article text for each entry."""
    articles = []
    rss_url = source_cfg["rss"]
    log.info(f"Fetching RSS: {source_cfg['name']} → {rss_url}")

    try:
        feed = feedparser.parse(rss_url)
        entries = feed.entries[:max_items]
    except Exception as e:
        log.warning(f"RSS parse error for {source_id}: {e}")
        return []

    for entry in entries:
        try:
            title = clean_html(getattr(entry, "title", "")).strip()
            url = getattr(entry, "link", "")
            snippet = clean_html(
                getattr(entry, "summary", "") or getattr(entry, "description", "")
            ).strip()
            publish_date = _parse_date(entry)

            if not title or not url:
                continue

            # Fetch full article text
            article_text = _fetch_article_text(url)
            if not article_text:
                article_text = snippet  # use RSS snippet as fallback

            articles.append(
                {
                    "source_id": source_id,
                    "source": source_cfg["name"],
                    "title": title,
                    "url": url,
                    "publish_date": publish_date,
                    "article_text": article_text,
                    "snippet": snippet,
                }
            )
            time.sleep(0.5)  # Polite crawl delay
        except Exception as e:
            log.debug(f"Error processing entry from {source_id}: {e}")
            continue

    log.info(f"  → {len(articles)} articles scraped from {source_cfg['name']}")
    return articles


# ── Public API ────────────────────────────────────────────────────────────────

def scrape_finance_news(
    sources: list[str] | None = None,
    max_per_source: int = 10,
) -> list[dict]:
    """
    Scrape finance news from all enabled sources.

    Args:
        sources: List of source IDs to scrape. Uses cfg.ENABLED_SOURCES if None.
        max_per_source: Max articles per source.

    Returns:
        List of raw article dicts.
    """
    if sources is None:
        sources = cfg.ENABLED_SOURCES

    all_articles: list[dict] = []
    for source_id in sources:
        source_cfg = SOURCES.get(source_id)
        if not source_cfg:
            log.warning(f"Unknown source: {source_id} — skipping")
            continue
        try:
            articles = _scrape_rss(source_id, source_cfg, max_items=max_per_source)
            all_articles.extend(articles)
        except Exception as e:
            log.error(f"Error scraping source {source_id}: {e}")
            continue

    log.info(f"Total raw articles scraped: {len(all_articles)}")
    return all_articles
