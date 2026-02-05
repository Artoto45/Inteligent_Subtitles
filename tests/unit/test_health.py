import pytest
from unittest.mock import patch, MagicMock
from src.utils.health import HealthChecker

def test_check_database_success():
    with patch("database.get_connection") as mock_conn:
        mock_conn.return_value.execute.return_value = None
        result = HealthChecker.check_database()
        assert result["status"] == "ok"

def test_check_database_failure():
    with patch("database.get_connection", side_effect=Exception("Connection Failed")):
        result = HealthChecker.check_database()
        assert result["status"] == "error"

def test_check_deepgram_missing_key():
    # Mock settings to return empty key
    with patch("src.utils.health.settings") as mock_settings:
        mock_settings.deepgram_api_key.get_secret_value.return_value = ""
        result = HealthChecker.check_deepgram()
        assert result["status"] == "error"

def test_run_diagnostics():
    with patch.object(HealthChecker, 'check_database', return_value={"status": "ok"}), \
         patch.object(HealthChecker, 'check_deepgram', return_value={"status": "ok"}), \
         patch.object(HealthChecker, 'check_openai', return_value={"status": "warning"}):
        
        report = HealthChecker.run_diagnostics()
        assert report["overall_system_status"] == "warning"
        assert report["database"]["status"] == "ok"
