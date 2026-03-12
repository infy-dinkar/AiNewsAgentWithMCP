"""
scripts/run_pipeline.py
────────────────────────
Standalone script to run the Finance Visual News Agent pipeline
WITHOUT needing the MCP server to be running separately.

Usage:
    python scripts/run_pipeline.py                     # Full pipeline
    python scripts/run_pipeline.py --dry-run           # Scrape only
    python scripts/run_pipeline.py --max-articles 5   # Limit articles
    python scripts/run_pipeline.py --sources yahoo_finance reuters
"""

import argparse
import json
import sys
from pathlib import Path

# Ensure project root is on sys.path
_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.config import ensure_dirs
from core.logger import get_logger
from core.state_manager import init_db, get_processed_count
from mcp_server.tools.pipeline import run_full_pipeline

log = get_logger("run_pipeline")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Finance Visual News Agent — Pipeline Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scripts/run_pipeline.py
  python scripts/run_pipeline.py --dry-run
  python scripts/run_pipeline.py --max-articles 5
  python scripts/run_pipeline.py --sources yahoo_finance reuters
        """,
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Scrape only — no LLM or image generation",
    )
    parser.add_argument(
        "--max-articles",
        type=int,
        default=None,
        help="Maximum number of articles to process (default: from .env)",
    )
    parser.add_argument(
        "--sources",
        nargs="+",
        default=None,
        choices=["yahoo_finance", "reuters", "economic_times", "moneycontrol"],
        help="News sources to scrape (default: all enabled in .env)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print pipeline results as JSON",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print("\n" + "=" * 60)
    print("  Finance Visual News Agent")
    print("=" * 60)

    ensure_dirs()
    init_db()

    already_processed = get_processed_count()
    print(f"  Previously processed articles: {already_processed}")
    print(f"  Mode: {'DRY RUN' if args.dry_run else 'FULL PIPELINE'}")
    if args.max_articles:
        print(f"  Max articles: {args.max_articles}")
    if args.sources:
        print(f"  Sources: {', '.join(args.sources)}")
    print("=" * 60 + "\n")

    result = run_full_pipeline(
        sources=args.sources,
        max_articles=args.max_articles,
        dry_run=args.dry_run,
    )

    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print("\n" + "=" * 60)
        print("  PIPELINE RESULTS")
        print("=" * 60)
        print(f"  Status:          {result.get('status', 'unknown')}")
        print(f"  Scraped:         {result.get('scraped', 0)} articles")
        print(f"  Cleaned:         {result.get('cleaned', 0)} articles")
        print(f"  New (unique):    {result.get('new_articles', 0)} articles")
        print(f"  Processed OK:    {result.get('processed_successfully', 0)}")
        print(f"  Failed:          {result.get('failed', 0)}")
        print(f"  Started:         {result.get('started_at', '')}")
        print(f"  Finished:        {result.get('finished_at', '')}")
        print("=" * 60)

        article_results = result.get("results", [])
        if article_results:
            print("\n  Per-Article Results:")
            for r in article_results:
                icon = "✓" if r["status"] == "success" else ("~" if r["status"] == "dry_run" else "✗")
                print(f"  [{icon}] [{r['status']:8s}] {r['title'][:65]}")
                if r.get("output_dir"):
                    print(f"            → {r['output_dir']}")
                if r.get("error"):
                    print(f"            ⚠ {r['error'][:80]}")

        print()


if __name__ == "__main__":
    main()
