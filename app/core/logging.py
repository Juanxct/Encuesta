"""
Logging configuration for the Statistical Data Validation Pipeline.

Provides a consistent logging setup so every pipeline stage
(ingesta, validador, limpiador, almacenamiento) emits structured,
traceable log messages.
"""

import logging
import sys


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure and return the root logger for the validation pipeline.

    Args:
        level: The minimum severity level to capture (default: INFO).

    Returns:
        A configured ``logging.Logger`` instance.
    """
    logger = logging.getLogger("validator_lm")
    logger.setLevel(level)

    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

    return logger
