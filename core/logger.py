"""
core/logger.py
──────────────
Centralised logging setup for Finance Visual News Agent.
"""

import logging
import sys
from pathlib import Path

from core.config import LOG_LEVEL, LOG_FILE


def get_logger(name: str = "finance_agent") -> logging.Logger:
    """Return a configured logger that writes to console and log file."""
    logger = logging.getLogger(name)

    if logger.handlers:
        # Already configured — return as-is to avoid duplicate handlers
        return logger

    logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

    fmt = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(fmt)
    logger.addHandler(console_handler)

    # File handler — create parent dirs if missing
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
        file_handler.setFormatter(fmt)
        logger.addHandler(file_handler)
    except Exception:
        pass  # If we can't write to file, console is enough

    logger.propagate = False
    return logger


# Default agent logger
log = get_logger("finance_agent")
