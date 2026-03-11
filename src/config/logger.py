import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from src.config.settings import settings

# Create logs directory if it doesn't exist
os.makedirs(settings.agent.logs_dir, exist_ok=True)

# Standard log format
formatter = logging.Formatter(
    fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

def setup_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        # Console handler to show what's happening
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        console_handler.setLevel(logging.INFO)
        logger.addHandler(console_handler)

        # File handler to save full history safely
        log_file = os.path.join(settings.agent.logs_dir, "agent_run.log")
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=5 * 1024 * 1024, # 5MB limit
            backupCount=3,
            encoding='utf-8'
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
        logger.addHandler(file_handler)

    return logger

# Create a default system logger
app_logger = setup_logger("sys")
