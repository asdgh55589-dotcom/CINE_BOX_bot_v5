"""
CINE BOX – Logging Module
Provides a rotating-file + colored-console logger used across the entire project.
"""

import logging
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional

from config import config

# ─── ANSI color codes for console output ──────────────────────────────────────
_COLORS = {
    "DEBUG":    "\033[36m",   # Cyan
    "INFO":     "\033[32m",   # Green
    "WARNING":  "\033[33m",   # Yellow
    "ERROR":    "\033[31m",   # Red
    "CRITICAL": "\033[35m",   # Magenta
    "RESET":    "\033[0m",
}


class _ColorFormatter(logging.Formatter):
    """Custom formatter that adds ANSI colors to console log levels."""

    FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FMT = "%Y-%m-%d %H:%M:%S"

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        color = _COLORS.get(record.levelname, _COLORS["RESET"])
        reset = _COLORS["RESET"]
        record.levelname = f"{color}{record.levelname}{reset}"
        formatter = logging.Formatter(self.FMT, datefmt=self.DATE_FMT)
        return formatter.format(record)


class _PlainFormatter(logging.Formatter):
    """Plain formatter for file output (no ANSI codes)."""

    FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
    DATE_FMT = "%Y-%m-%d %H:%M:%S"

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        formatter = logging.Formatter(self.FMT, datefmt=self.DATE_FMT)
        return formatter.format(record)


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Return a named logger configured with both a rotating file handler
    and a colored console handler.

    Args:
        name: Logger name (typically __name__ from the calling module).

    Returns:
        Configured :class:`logging.Logger` instance.
    """
    logger = logging.getLogger(name or "cine_box")

    # Avoid duplicate handlers when get_logger is called multiple times
    if logger.handlers:
        return logger

    logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # ── Console handler ──────────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(_ColorFormatter())
    console_handler.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))

    # ── Rotating file handler ────────────────────────────────────────────────
    try:
        file_handler = RotatingFileHandler(
            filename=config.LOG_FILE,
            maxBytes=config.LOG_MAX_BYTES,
            backupCount=config.LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(_PlainFormatter())
        file_handler.setLevel(logging.DEBUG)
        logger.addHandler(file_handler)
    except OSError as exc:
        # If log file cannot be created (e.g., read-only filesystem), skip it
        print(f"[WARNING] Could not create log file '{config.LOG_FILE}': {exc}", file=sys.stderr)

    logger.addHandler(console_handler)
    logger.propagate = False

    return logger


# Root application logger — import this directly in modules
logger = get_logger("cine_box")
