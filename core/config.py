"""
core/config.py
──────────────
Central configuration loader for Finance Visual News Agent.
Reads from .env file (or environment) and exposes typed config objects.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from the project root (two levels up from core/)
_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / ".env", override=False)


# ── LLM ─────────────────────────────────────────────────────────────────────

LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "groq").lower()

GROQ_API_KEY: str = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama3-8b-8192")

OPENROUTER_API_KEY: str = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_MODEL: str = os.getenv("OPENROUTER_MODEL", "mistralai/mistral-7b-instruct")
OPENROUTER_BASE_URL: str = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")

OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3")

# ── Image Generation ─────────────────────────────────────────────────────────

IMAGE_PROVIDER: str = os.getenv("IMAGE_PROVIDER", "pillow").lower()

HF_API_KEY: str = os.getenv("HF_API_KEY", "")
HF_IMAGE_MODEL: str = os.getenv(
    "HF_IMAGE_MODEL", "stabilityai/stable-diffusion-2-1"
)

REPLICATE_API_KEY: str = os.getenv("REPLICATE_API_KEY", "")

# ── Pipeline ─────────────────────────────────────────────────────────────────

MAX_ARTICLES_PER_RUN: int = int(os.getenv("MAX_ARTICLES_PER_RUN", "10"))
MIN_ARTICLE_LENGTH: int = int(os.getenv("MIN_ARTICLE_LENGTH", "150"))
DRY_RUN: bool = os.getenv("DRY_RUN", "false").lower() == "true"

ENABLED_SOURCES: list[str] = [
    s.strip()
    for s in os.getenv(
        "ENABLED_SOURCES", "yahoo_finance,reuters,economic_times,moneycontrol"
    ).split(",")
    if s.strip()
]

# ── Storage ──────────────────────────────────────────────────────────────────

OUTPUT_DIR: Path = _ROOT / os.getenv("OUTPUT_DIR", "outputs")
DATA_DIR: Path = _ROOT / os.getenv("DATA_DIR", "data")
STATE_DB_PATH: Path = _ROOT / os.getenv(
    "STATE_DB_PATH", "data/state/processed_articles.db"
)
RAW_ARTICLES_DIR: Path = DATA_DIR / "raw_articles"
CLEANED_ARTICLES_DIR: Path = DATA_DIR / "cleaned_articles"
PROCESSED_DIR: Path = DATA_DIR / "processed"

# ── Logging ───────────────────────────────────────────────────────────────────

LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()
LOG_FILE: Path = _ROOT / os.getenv("LOG_FILE", "data/agent.log")


def ensure_dirs() -> None:
    """Create all required directories if they don't exist."""
    for d in [
        OUTPUT_DIR,
        DATA_DIR,
        STATE_DB_PATH.parent,
        RAW_ARTICLES_DIR,
        CLEANED_ARTICLES_DIR,
        PROCESSED_DIR,
        LOG_FILE.parent,
    ]:
        d.mkdir(parents=True, exist_ok=True)
