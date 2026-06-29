"""
HEXA OS - Centralized Logging System
========================================
Structured logging with rotation, filtering, and multiple outputs.
"""

import sys
import os
from pathlib import Path
from loguru import logger


class HEXALogger:
    """Configurable logging system for HEXA OS."""

    _initialized = False

    @classmethod
    def initialize(
        cls,
        log_dir: str = "Logs",
        level: str = "INFO",
        rotation: str = "10 MB",
        retention: str = "30 days",
    ) -> None:
        """Initialize the logging system with file and console outputs."""
        if cls._initialized:
            return

        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)

        logger.remove()

        logger.add(
            sys.stderr,
            level=level,
            format=(
                "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
                "<level>{level: <8}</level> | "
                "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
                "<level>{message}</level>"
            ),
            colorize=True,
            backtrace=True,
            diagnose=True,
        )

        logger.add(
            str(log_path / "HEXA_{time:YYYY-MM-DD}.log"),
            level=level,
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
                "{level: <8} | "
                "{name}:{function}:{line} | "
                "{message}"
            ),
            rotation=rotation,
            retention=retention,
            compression="zip",
            encoding="utf-8",
            backtrace=True,
            diagnose=True,
        )

        logger.add(
            str(log_path / "HEXA_errors_{time:YYYY-MM-DD}.log"),
            level="ERROR",
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
                "{level: <8} | "
                "{name}:{function}:{line} | "
                "{message}"
            ),
            rotation=rotation,
            retention=retention,
            compression="zip",
            encoding="utf-8",
            backtrace=True,
            diagnose=True,
        )

        logger.add(
            str(log_path / "HEXA_security_{time:YYYY-MM-DD}.log"),
            level="WARNING",
            format=(
                "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
                "{level: <8} | "
                "{name}:{function}:{line} | "
                "{message}"
            ),
            rotation="1 day",
            retention="90 days",
            compression="zip",
            encoding="utf-8",
            filter=lambda record: "security" in record["extra"].get("module", ""),
        )

        cls._initialized = True
        logger.info("HEXA OS logging system initialized")

    @classmethod
    def get_logger(cls, module: str) -> "logger":
        """Get a module-specific logger."""
        return logger.bind(module=module)
