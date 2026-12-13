"""Application-wide logging configuration for Numis.

Provides a configured ``logging`` logger that writes to both the console
and a log file in the user config directory. Replaces ad-hoc ``print()``
calls used for diagnostics and error reporting.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from Modules.config import config

_LOGGER_NAME = "numis"
_LOG_FILE = os.path.join(config.BASE_DIR, "numis.log")
_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_BACKUP_COUNT = 3


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return the application logger.

    Safe to call multiple times; handlers are only added once.
    """
    logger = logging.getLogger(_LOGGER_NAME)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    logger.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler (useful during development / terminal launch).
    # A windowed build on Windows has no console: sys.stdout is None there.
    if sys.stdout is not None:
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(level)
        ch.setFormatter(fmt)
        logger.addHandler(ch)

    # File handler in the user config dir
    try:
        log_dir = os.path.dirname(_LOG_FILE)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        fh = RotatingFileHandler(
            _LOG_FILE, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT
        )
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError:
        # If we can't write a log file, console-only logging is still useful.
        pass

    return logger


def get_logger() -> logging.Logger:
    """Return the configured application logger, setting it up if needed."""
    return logging.getLogger(_LOGGER_NAME)


# Module-level convenience logger (configured on first use via setup_logging).
logger = logging.getLogger(_LOGGER_NAME)
