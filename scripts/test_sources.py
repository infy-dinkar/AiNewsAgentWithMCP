"""
scripts/test_sources.py
────────────────────────
Quick diagnostic script that tests each news source
and prints article counts without running the full pipeline.

Usage:
    python scripts/test_sources.py
    python scripts/test_sources.py --source yahoo_finance
"""

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.config import ensure_dirs, ENABLED_SOURCES
from mcp_server.tools.scrape import SOURCES, _scrape_rss

ensure_dirs()


def test_source(source_id: str) -> None:
    cfg = SOURCES.get(source_id)
    if not cfg:
        print(f"  [?] Unknown source: {source_id}")
        return

    print(f"\n  Testing: {cfg['name']}")
    print(f"  RSS:     {cfg['rss']}")
    try:
        articles = _scrape_rss(source_id, cfg, max_items=3)
        if articles:
            print(f"  Status:  ✓ OK — {len(articles)} articles fetched")
            for a in articles[:2]:
                print(f"    • {a['title'][:70]}")
                print(f"      URL: {a['url'][:70]}")
                print(f"      Text len: {len(a.get('article_text', ''))} chars")
        else:
            print("  Status:  ⚠ No articles returned")
    except Exception as e:
        print(f"  Status:  ✗ Error — {e}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Test finance news sources")
    parser.add_argument(
        "--source",
        choices=list(SOURCES.keys()),
        default=None,
        help="Test a specific source only",
    )
    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("  Finance Visual News Agent — Source Tester")
    print("=" * 60)

    sources_to_test = [args.source] if args.source else list(SOURCES.keys())

    for source_id in sources_to_test:
        test_source(source_id)

    print("\n" + "=" * 60 + "\n")


if __name__ == "__main__":
    main()
