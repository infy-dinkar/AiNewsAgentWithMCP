"""
main.py
────────
Unified entry point for Finance Visual News Agent.

Usage:
    python main.py                    # Run full pipeline
    python main.py pipeline           # Same as above
    python main.py pipeline --dry-run # Scrape only
    python main.py server             # Start MCP server
    python main.py test               # Test news sources
    python main.py status             # Show DB stats
"""

import sys
import argparse
from pathlib import Path

# Ensure project root is on sys.path
_ROOT = Path(__file__).parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from core.config import ensure_dirs
from core.logger import get_logger
from core.state_manager import init_db

log = get_logger("main")


def cmd_pipeline(args: argparse.Namespace) -> None:
    """Run the full pipeline."""
    from mcp_server.tools.pipeline import run_full_pipeline
    import json

    ensure_dirs()
    init_db()

    result = run_full_pipeline(
        sources=getattr(args, "sources", None),
        max_articles=getattr(args, "max_articles", None),
        dry_run=getattr(args, "dry_run", False),
    )

    if getattr(args, "json_out", False):
        print(json.dumps(result, indent=2, default=str))
    else:
        print(f"\n✓ Pipeline complete: {result.get('processed_successfully', 0)} articles processed")
        print(f"  Failed: {result.get('failed', 0)}")
        print(f"  New unique articles found: {result.get('new_articles', 0)}")


def cmd_server(_args: argparse.Namespace) -> None:
    """Start the FastMCP server."""
    ensure_dirs()
    init_db()
    log.info("Starting Finance Visual News Agent MCP Server…")
    # Import and run — this blocks until server stops
    from mcp_server.server import mcp
    mcp.run()


def cmd_test(_args: argparse.Namespace) -> None:
    """Run source diagnostic tests."""
    import scripts.test_sources as ts
    ts.main()


def cmd_status(_args: argparse.Namespace) -> None:
    """Show state DB statistics."""
    ensure_dirs()
    init_db()
    from core.state_manager import get_processed_count, get_all_processed_hashes
    count = get_processed_count()
    hashes = get_all_processed_hashes()
    print(f"\n  Finance Visual News Agent — DB Status")
    print(f"  Total processed articles : {count}")
    print(f"  Unique URL hashes        : {len(hashes['url_hashes'])}")
    print(f"  State DB                 : {_ROOT / 'data/state/processed_articles.db'}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Finance Visual News Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Commands:
  pipeline   Run the full scrape → LLM → image pipeline (default)
  server     Start the FastMCP MCP server
  test       Test news source connectivity
  status     Show processed article count from DB

Pipeline options (used with 'pipeline' or as default):
  --dry-run            Scrape only, skip LLM and image steps
  --max-articles N     Process at most N articles
  --sources S [S ...]  Scrape only listed sources
  --json               Output full results as JSON
        """,
    )
    sub = parser.add_subparsers(dest="command")

    # pipeline sub-command
    p_pipeline = sub.add_parser("pipeline", help="Run the full pipeline")
    p_pipeline.add_argument("--dry-run", action="store_true")
    p_pipeline.add_argument("--max-articles", type=int, default=None)
    p_pipeline.add_argument("--sources", nargs="+", default=None)
    p_pipeline.add_argument("--json", dest="json_out", action="store_true")

    # server sub-command
    sub.add_parser("server", help="Start MCP server")

    # test sub-command
    sub.add_parser("test", help="Test news sources")

    # status sub-command
    sub.add_parser("status", help="Show DB stats")

    args = parser.parse_args()

    # Default to 'pipeline' if no sub-command given
    if not args.command or args.command == "pipeline":
        if not args.command:
            # Re-parse with pipeline defaults
            args.dry_run = False
            args.max_articles = None
            args.sources = None
            args.json_out = False
        cmd_pipeline(args)

    elif args.command == "server":
        cmd_server(args)

    elif args.command == "test":
        cmd_test(args)

    elif args.command == "status":
        cmd_status(args)


if __name__ == "__main__":
    main()
