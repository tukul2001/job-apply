import os
import sys

from loguru import logger

from app.core.config import settings


def setup_logging(level: str | None = None) -> None:
    """Configure loguru for the backend.

    Single structured sink to stdout; no secrets ever enter the log sink.
    `diagnose=False` so loguru never prints local variable values (which could
    contain credentials from request headers/body).
    """
    log_level = (level or os.environ.get("LOG_LEVEL", "INFO")).upper()
    logger.remove()
    logger.add(
        sys.stdout,
        level=log_level,
        backtrace=True,
        diagnose=False,
    )
    logger.info("Logging initialized for {} (level={})", settings.PROJECT_NAME, log_level)
