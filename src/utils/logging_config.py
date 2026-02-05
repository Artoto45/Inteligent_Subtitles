import logging
import logging.handlers
import os
import sys

# Constants
LOG_DIR = "logs"
LOG_FORMAT = "%(asctime)s | %(name)s | %(levelname)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

def setup_logging(name: str = None, log_file: str = "campaign_kings.log", level: int = logging.INFO):
    """
    Setup logging configuration.
    
    Args:
        name: Logger name. If None, returns root logger (but configured).
        log_file: Name of the log file within LOG_DIR.
        level: Logging level (default INFO).
    
    Returns:
        logger instance.
    """
    
    # Ensure logs dir exists
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)
        
    full_log_path = os.path.join(LOG_DIR, log_file)
    error_log_path = os.path.join(LOG_DIR, "errors.log")

    # Formatter
    formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)

    # 1. Console Handler
    console_handler = logging.StreamHandler(sys.stderr) # Use stderr to keep stdout clean for piping
    console_handler.setFormatter(formatter)
    console_handler.setLevel(level)

    # 2. Rotating File Handler (General) - 10MB x 5
    file_handler = logging.handlers.RotatingFileHandler(
        full_log_path, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
    )
    file_handler.setFormatter(formatter)
    file_handler.setLevel(level)
    
    # 3. Rotating File Handler (Errors only)
    error_handler = logging.handlers.RotatingFileHandler(
        error_log_path, maxBytes=5*1024*1024, backupCount=3, encoding='utf-8'
    )
    error_handler.setFormatter(formatter)
    error_handler.setLevel(logging.ERROR)

    # Get Logger
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Avoid duplicate handlers if setup needed multiple times
    if not logger.handlers:
        logger.addHandler(console_handler)
        logger.addHandler(file_handler)
        logger.addHandler(error_handler)
    
    return logger
