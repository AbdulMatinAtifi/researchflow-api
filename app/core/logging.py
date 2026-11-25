"""Minimal application logging configuration."""

import logging


def configure_logging(log_level: str = "INFO") -> None:
    """Configure the root logger without replacing existing handlers."""
    level = getattr(logging, log_level.upper(), logging.INFO)
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    logging.getLogger().setLevel(level)
