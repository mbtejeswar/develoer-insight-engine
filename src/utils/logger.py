"""
Logging Configuration with Structured Output and File Rotation
Provides console and file logging with automatic rotation
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from typing import Optional

from config.settings import get_settings


# Color codes for terminal output
class LogColors:
    """ANSI color codes for different log levels"""
    GREY = '\033[90m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD_RED = '\033[1;91m'
    RESET = '\033[0m'

    # Level to color mapping
    LEVEL_COLORS = {
        logging.DEBUG: GREY,
        logging.INFO: CYAN,
        logging.WARNING: YELLOW,
        logging.ERROR: RED,
        logging.CRITICAL: BOLD_RED,
    }


class ColoredFormatter(logging.Formatter):
    """Custom formatter with color support for console output"""

    def __init__(self, use_colors: bool = True, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.use_colors = use_colors

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors if enabled"""
        if self.use_colors:
            # Add color to levelname
            levelcolor = LogColors.LEVEL_COLORS.get(record.levelno, LogColors.RESET)
            record.levelname = f"{levelcolor}{record.levelname}{LogColors.RESET}"
            # Add color to message
            if record.levelno >= logging.ERROR:
                record.msg = f"{LogColors.RED}{record.msg}{LogColors.RESET}"

        return super().format(record)


def setup_logging(
    log_level: Optional[str] = None,
    log_dir: Optional[Path] = None,
    app_name: Optional[str] = None
) -> None:
    """
    Setup application logging with console and file handlers

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_dir: Directory for log files
        app_name: Application name for log file naming
    """

    # Get settings if parameters not provided
    if log_level is None or log_dir is None or app_name is None:
        settings = get_settings()
        log_level = log_level or settings.log_level
        log_dir = log_dir or Path("logs")
        app_name = app_name or settings.app_name

    # Create logs directory if it doesn't exist
    log_dir.mkdir(parents=True, exist_ok=True)

    # Get root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # Remove any existing handlers to avoid duplicates
    root_logger.handlers.clear()

    # Console Handler (with colors)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)  # Console shows everything
    console_formatter = ColoredFormatter(
        use_colors=True,
        fmt='%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_formatter)
    root_logger.addHandler(console_handler)

    # Main Log File Handler (with rotation)
    main_log_file = log_dir / f"{app_name.lower().replace(' ', '_')}.log"
    file_handler = RotatingFileHandler(
        main_log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=7,  # Keep 7 backup files
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        fmt='%(asctime)s | %(levelname)-8s | %(name)-25s | %(funcName)-20s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)

    # Error Log File Handler (errors only, with rotation)
    error_log_file = log_dir / f"{app_name.lower().replace(' ', '_')}_errors.log"
    error_handler = RotatingFileHandler(
        error_log_file,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,  # Keep 3 backup files
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_formatter = logging.Formatter(
        fmt='%(asctime)s | %(levelname)-8s | %(name)-25s | %(funcName)-20s | %(pathname)-30s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    error_handler.setFormatter(error_formatter)
    root_logger.addHandler(error_handler)

    # Log initialization
    root_logger.info(f"Logging initialized: {app_name}")
    root_logger.info(f"Main log file: {main_log_file.absolute()}")
    root_logger.info(f"Error log file: {error_log_file.absolute()}")


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance with the given name

    Args:
        name: Logger name (typically __name__ from the calling module)

    Returns:
        Logger instance configured with our setup
    """
    return logging.getLogger(name)
