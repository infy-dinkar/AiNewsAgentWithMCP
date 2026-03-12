"""
mcp_server/server.py
─────────────────────
FastMCP server — Finance Visual News Agent

Registers all pipeline tools as MCP tools and exposes them
via the Model Context Protocol.

Run:
    python mcp_server/server.py
or via:
    python main.py server
"""

import sys
from pathlib import Path

# Ensure project root is on sys.path
_ROOT = Path(__file__).parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from fastmcp import FastMCP  # type: ignore
from pydantic import BaseModel, Field
from typing import Optional

# Initialise DB on startup
from core.state_manager import init_db
from core.config import ensure_dirs
from core.logger import get_logger

log = get_logger("server")

# ── Import tool implementations ───────────────────────────────────────────────
from mcp_server.tools.scrape import scrape_finance_news as _scrape
from mcp_server.tools.clean import clean_articles as _clean, clean_article as _clean_one
from mcp_server.tools.dedup import deduplicate_articles as _dedup, filter_new_articles as _filter
from mcp_server.tools.summarize import summarize_article as _summarize
from mcp_server.tools.headline import generate_headline as _headline
from mcp_server.tools.image_prompt import build_image_prompt as _img_prompt
from mcp_server.tools.image_gen import generate_image as _img_gen
from mcp_server.tools.storage import save_news_package as _save
from mcp_server.tools.pipeline import run_full_pipeline as _pipeline
from core.state_manager import mark_processed as _mark_processed

# ── FastMCP App ───────────────────────────────────────────────────────────────

mcp = FastMCP(
    "Finance Visual News Agent",
    instructions=(
        "A pipeline that scrapes finance news, generates professional headlines "
        "using an LLM, creates finance-themed images, and saves a structured bundle "
        "for each article. Use run_full_pipeline to execute the entire workflow."
    ),
)


# ── Pydantic Schemas ──────────────────────────────────────────────────────────

class ScrapeInput(BaseModel):
    sources: Optional[list[str]] = Field(
        default=None,
        description="Source IDs to scrape. Options: yahoo_finance, reuters, economic_times, moneycontrol",
    )
    max_per_source: int = Field(default=10, description="Max articles per source")


class CleanInput(BaseModel):
    articles: list[dict] = Field(description="List of raw article dicts from scrape_finance_news")


class DeduplicateInput(BaseModel):
    articles: list[dict] = Field(description="List of cleaned article dicts to deduplicate")


class FilterInput(BaseModel):
    articles: list[dict] = Field(description="List of cleaned article dicts")
    max_articles: Optional[int] = Field(default=None, description="Hard cap on results")


class SummarizeInput(BaseModel):
    article: dict = Field(description="Cleaned article dict with 'title' and 'article_text'")


class HeadlineInput(BaseModel):
    summary: str = Field(description="2-3 sentence LLM-generated article summary")


class ImagePromptInput(BaseModel):
    headline: str = Field(description="Professional finance headline")
    source: str = Field(default="", description="News source name")


class ImageGenInput(BaseModel):
    prompt: str = Field(description="Full image generation prompt")
    headline: str = Field(default="", description="Headline for Pillow fallback overlay")
    source: str = Field(default="", description="Source name for Pillow fallback overlay")
    output_path: Optional[str] = Field(default=None, description="Output file path for PNG")


class SavePackageInput(BaseModel):
    raw_article: dict = Field(description="Original raw article dict")
    cleaned_article: dict = Field(description="Cleaned article dict")
    summary: str = Field(description="LLM-generated summary")
    headline: str = Field(description="LLM-generated headline")
    image_prompt: str = Field(description="Image generation prompt used")
    image_path: Optional[str] = Field(default=None, description="Path to generated image file")


class MarkProcessedInput(BaseModel):
    url: str
    url_hash: str
    title: str = ""
    title_hash: str = ""
    content_hash: str = ""
    source: str = ""
    headline: str = ""
    summary: str = ""
    output_dir: str = ""


class PipelineInput(BaseModel):
    sources: Optional[list[str]] = Field(default=None, description="Source IDs to scrape")
    max_articles: Optional[int] = Field(default=None, description="Max articles to process")
    dry_run: Optional[bool] = Field(default=None, description="Scrape only, no LLM or images")


# ── MCP Tools ─────────────────────────────────────────────────────────────────

@mcp.tool()
def scrape_finance_news(inp: ScrapeInput) -> list[dict]:
    """
    Scrape recent finance news articles from RSS feeds.
    Returns raw article dicts with: source, title, url, publish_date, article_text, snippet.
    """
    return _scrape(sources=inp.sources, max_per_source=inp.max_per_source)


@mcp.tool()
def clean_articles(inp: CleanInput) -> list[dict]:
    """
    Clean and normalise raw article text.
    Strips HTML, boilerplate, URLs. Filters out invalid/too-short articles.
    Returns cleaned article dicts with an is_valid flag.
    """
    return _clean(inp.articles)


@mcp.tool()
def deduplicate_articles(inp: DeduplicateInput) -> list[dict]:
    """
    Remove duplicate articles using URL hash, content hash, title hash,
    and fuzzy title similarity (RapidFuzz). Checks against the persistent state DB.
    """
    return _dedup(inp.articles)


@mcp.tool()
def filter_new_articles(inp: FilterInput) -> list[dict]:
    """
    Deduplicate articles and apply a hard cap on the number returned.
    Combines deduplicate_articles with MAX_ARTICLES_PER_RUN config.
    """
    return _filter(inp.articles, max_articles=inp.max_articles)


@mcp.tool()
def summarize_article(inp: SummarizeInput) -> str:
    """
    Generate a 2-3 sentence professional financial summary of the article
    using the configured LLM (Groq / OpenRouter / Ollama).
    """
    return _summarize(inp.article)


@mcp.tool()
def generate_headline(inp: HeadlineInput) -> str:
    """
    Generate a Reuters/Bloomberg-style financial news headline (6-12 words)
    from an article summary using the configured LLM.
    """
    return _headline(inp.summary)


@mcp.tool()
def build_image_prompt(inp: ImagePromptInput) -> str:
    """
    Convert a finance headline into a detailed Stable Diffusion / HuggingFace
    image generation prompt with finance-themed visual enrichments.
    """
    return _img_prompt(headline=inp.headline, source=inp.source)


@mcp.tool()
def generate_image(inp: ImageGenInput) -> str:
    """
    Generate a finance-themed image using HuggingFace Inference API.
    Automatically falls back to a Pillow-rendered local image if the API fails.
    Returns the absolute path of the saved PNG file.
    """
    return _img_gen(
        prompt=inp.prompt,
        headline=inp.headline,
        source=inp.source,
        output_path=inp.output_path,
    )


@mcp.tool()
def save_news_package(inp: SavePackageInput) -> str:
    """
    Save the complete article bundle (raw, cleaned, summary, headline,
    image prompt, image, metadata) to the structured output directory.
    Returns the output directory path.
    """
    return _save(
        raw_article=inp.raw_article,
        cleaned_article=inp.cleaned_article,
        summary=inp.summary,
        headline=inp.headline,
        image_prompt=inp.image_prompt,
        image_path=inp.image_path,
    )


@mcp.tool()
def mark_article_processed(inp: MarkProcessedInput) -> str:
    """
    Mark an article as processed in the persistent SQLite state database
    so it won't be scraped or processed again in future runs.
    """
    _mark_processed(
        url=inp.url,
        url_hash=inp.url_hash,
        title=inp.title,
        title_hash=inp.title_hash,
        content_hash=inp.content_hash,
        source=inp.source,
        headline=inp.headline,
        summary=inp.summary,
        output_dir=inp.output_dir,
    )
    return f"Marked as processed: {inp.url[:80]}"


@mcp.tool()
def run_full_pipeline(inp: PipelineInput) -> dict:
    """
    Run the complete Finance Visual News Agent pipeline end-to-end:
    scrape → clean → deduplicate → [summarize → headline → image_prompt
    → generate_image → save_package → mark_processed] for each article.

    Returns a summary dict with statistics and per-article results.
    """
    return _pipeline(
        sources=inp.sources,
        max_articles=inp.max_articles,
        dry_run=inp.dry_run,
    )


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    ensure_dirs()
    init_db()
    log.info("Starting Finance Visual News Agent MCP Server…")
    mcp.run()
