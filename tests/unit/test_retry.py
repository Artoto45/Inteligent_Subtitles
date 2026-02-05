import pytest
import time
from src.utils.retry import retry_operation

# Mock exception for testing
class MyError(Exception):
    pass

def test_retry_success():
    """Verify that function executes normally if no error."""
    mock = {"count": 0}
    
    @retry_operation(max_retries=3, base_delay=0.01)
    def my_func():
        mock["count"] += 1
        return "success"
        
    assert my_func() == "success"
    assert mock["count"] == 1

def test_retry_eventual_success():
    """Verify that function retries and eventually succeeds."""
    mock = {"count": 0}
    
    @retry_operation(max_retries=3, base_delay=0.01)
    def my_func():
        mock["count"] += 1
        if mock["count"] < 3:
            raise MyError("Transient failure")
        return "success"
        
    assert my_func() == "success"
    assert mock["count"] == 3

def test_retry_failure():
    """Verify that function raises exception after max retries."""
    mock = {"count": 0}
    
    @retry_operation(max_retries=2, base_delay=0.01)
    def my_func():
        mock["count"] += 1
        raise MyError("Persistent failure")
        
    with pytest.raises(MyError):
        my_func()
        
    # Attempts: Initial call + 2 retries = 3 calls
    assert mock["count"] == 3

def test_specific_exception():
    """Verify that retry only catches specified exceptions."""
    mock = {"count": 0}
    
    # Configure to only retry MyError, but we raise ValueError
    @retry_operation(max_retries=3, base_delay=0.01, exceptions=(MyError,))
    def my_func():
        mock["count"] += 1
        raise ValueError("Unexpected error")
        
    with pytest.raises(ValueError):
        my_func()
        
    # Should not retry
    assert mock["count"] == 1
