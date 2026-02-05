import sqlite3
import os
import os
import urllib.request
import urllib.error
from src.config.settings import settings
import database
from src.utils.logging_config import setup_logging

logger = setup_logging("HealthCheck")

class HealthChecker:
    @staticmethod
    def check_database() -> dict:
        try:
            # Check connection
            conn = database.get_connection()
            conn.execute("SELECT 1")
            conn.close()
            return {"status": "ok", "message": "Database connected successfully."}
        except Exception as e:
            logger.error(f"Health Check DB Failed: {e}")
            return {"status": "error", "message": str(e)}

    @staticmethod
    def check_deepgram() -> dict:
        api_key = settings.deepgram_api_key.get_secret_value()
        if not api_key or api_key == "DEEPGRAM_API_KEY":
            return {"status": "error", "message": "Deepgram API Key not configured."}
        
        # Simple HTTP Check (Validation Endpoint not standard, so basic ping or check usage)
        # Deepgram doesn't have a simple 'ping' auth endpoint that is cheap.
        # We'll just verify the key isn't empty and maybe reachability to api.deepgram.com
        try:
             urllib.request.urlopen("https://api.deepgram.com", timeout=3)
             return {"status": "ok", "message": "Deepgram API Key present and API reachable."}
        except urllib.error.HTTPError as e:
            # 404 is expected for root endpoint, but proves connectivity
            if e.code == 404:
                return {"status": "ok", "message": "Deepgram API reachable (Connectivity Confirmed)."}
            return {"status": "warning", "message": f"Deepgram API Error: {e}"}
        except Exception as e:
             return {"status": "warning", "message": f"Deepgram API unreachable: {e}"}

    @staticmethod
    def check_openai() -> dict:
        api_key = settings.openai_api_key.get_secret_value() if settings.openai_api_key else None
        if not api_key:
            return {"status": "warning", "message": "OpenAI API Key missing. Semantic Layer disabled."}
        
        return {"status": "ok", "message": "OpenAI configured."}

    @staticmethod
    def run_diagnostics() -> dict:
        results = {
            "database": HealthChecker.check_database(),
            "deepgram": HealthChecker.check_deepgram(),
            "openai": HealthChecker.check_openai()
        }
        
        # Overall status
        overall = "ok"
        for k, v in results.items():
            if v["status"] == "error":
                overall = "error"
            elif v["status"] == "warning" and overall != "error":
                overall = "warning"
                
        results["overall_system_status"] = overall
        return results
