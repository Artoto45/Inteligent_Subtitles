import time
import functools
from typing import Type, Tuple, Union
from src.utils.logging_config import setup_logging

logger = setup_logging("Retry")

def retry_operation(
    max_retries: int = 3,
    base_delay: float = 0.5,
    backoff_factor: float = 2.0,
    exceptions: Union[Type[Exception], Tuple[Type[Exception], ...]] = Exception
):
    """
    Decorator to retry a function upon specific exceptions.
    
    Args:
        max_retries: Maximum number of retry attempts (default 3).
        base_delay: Initial delay in seconds (default 0.5).
        backoff_factor: Multiplier for delay after each failure (default 2.0).
        exceptions: Exception type(s) to catch and retry (default Exception).
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            delay = base_delay
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        logger.warning(
                            f"Operation '{func.__name__}' failed with {type(e).__name__}: {e}. "
                            f"Retrying in {delay:.2f}s... (Attempt {attempt + 1}/{max_retries})"
                        )
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        logger.error(
                            f"Operation '{func.__name__}' failed after {max_retries} retries. "
                            f"Last error: {e}"
                        )
            
            # If we exit the loop, we failed all attempts
            if last_exception:
                raise last_exception
        return wrapper
    return decorator
