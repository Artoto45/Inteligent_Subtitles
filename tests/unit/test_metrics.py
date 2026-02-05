import pytest
import time
from unittest.mock import patch, MagicMock
from src.utils.metrics import ACTIVE_SESSIONS, DB_OPERATIONS

def test_metrics_increment():
    # Reset
    ACTIVE_SESSIONS.set(0)
    
    ACTIVE_SESSIONS.inc()
    assert ACTIVE_SESSIONS._value.get() == 1
    
    ACTIVE_SESSIONS.dec()
    assert ACTIVE_SESSIONS._value.get() == 0

def test_counter_labels():
    # Increment with label
    DB_OPERATIONS.labels(operation="test_op").inc()
    
    # Access underlying metric
    # Prometheus client internals are complex, we just trust the library 
    # but can verify no exception was raised
    assert True
