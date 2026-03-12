"""
core/state_manager.py
─────────────────────
Persistent state storage using SQLite.
Tracks which articles have already been processed to avoid
reprocessing the same article across runs.
"""

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

import core.config as cfg
from core.logger import get_logger

log = get_logger("state_manager")

# Thread-local lock for SQLite writes
_write_lock = threading.Lock()


def _get_db_path() -> Path:
    path = cfg.STATE_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


@contextmanager
def _get_conn():
    """Context manager that yields a SQLite connection."""
    conn = sqlite3.connect(str(_get_db_path()), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db() -> None:
    """Create the processed_articles table if it doesn't exist."""
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS processed_articles (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                url             TEXT    NOT NULL,
                url_hash        TEXT    NOT NULL,
                title           TEXT,
                title_hash      TEXT,
                content_hash    TEXT,
                source          TEXT,
                processed_at    TEXT    NOT NULL,
                headline        TEXT,
                summary         TEXT,
                output_dir      TEXT
            )
            """
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_url_hash ON processed_articles(url_hash)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_content_hash ON processed_articles(content_hash)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_title_hash ON processed_articles(title_hash)"
        )
        conn.commit()
    log.debug("State DB initialised")


def is_processed(
    url_hash: str,
    title_hash: Optional[str] = None,
    content_hash: Optional[str] = None,
) -> bool:
    """
    Return True if this article was already processed.
    Checks url_hash first, then optionally title_hash and content_hash.
    """
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT id FROM processed_articles WHERE url_hash = ?", (url_hash,)
        ).fetchone()
        if row:
            return True
        if title_hash:
            row = conn.execute(
                "SELECT id FROM processed_articles WHERE title_hash = ?", (title_hash,)
            ).fetchone()
            if row:
                return True
        if content_hash:
            row = conn.execute(
                "SELECT id FROM processed_articles WHERE content_hash = ?",
                (content_hash,),
            ).fetchone()
            if row:
                return True
    return False


def mark_processed(
    url: str,
    url_hash: str,
    title: str = "",
    title_hash: str = "",
    content_hash: str = "",
    source: str = "",
    headline: str = "",
    summary: str = "",
    output_dir: str = "",
) -> None:
    """Insert a record to mark an article as processed."""
    with _write_lock:
        with _get_conn() as conn:
            try:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO processed_articles
                        (url, url_hash, title, title_hash, content_hash,
                         source, processed_at, headline, summary, output_dir)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        url,
                        url_hash,
                        title,
                        title_hash,
                        content_hash,
                        source,
                        datetime.utcnow().isoformat(),
                        headline,
                        summary,
                        output_dir,
                    ),
                )
                conn.commit()
                log.debug(f"Marked as processed: {url[:80]}…")
            except sqlite3.IntegrityError:
                pass  # Already exists — fine


def get_all_processed_hashes() -> dict[str, set[str]]:
    """Return sets of already-seen url_hash, title_hash, and content_hash."""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT url_hash, title_hash, content_hash FROM processed_articles"
        ).fetchall()
    result: dict[str, set[str]] = {
        "url_hashes": set(),
        "title_hashes": set(),
        "content_hashes": set(),
    }
    for row in rows:
        if row["url_hash"]:
            result["url_hashes"].add(row["url_hash"])
        if row["title_hash"]:
            result["title_hashes"].add(row["title_hash"])
        if row["content_hash"]:
            result["content_hashes"].add(row["content_hash"])
    return result


def get_processed_count() -> int:
    """Return total number of processed articles."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT COUNT(*) as cnt FROM processed_articles"
        ).fetchone()
        return row["cnt"] if row else 0
