from prometheus_client import Counter, Gauge, start_http_server
from src.utils.logging_config import setup_logging
import threading

logger = setup_logging("Metrics")

# Define Metrics
ACTIVE_SESSIONS = Gauge('campaign_kings_active_sessions', 'Number of currently active calls')
TRANSCRIPTS_PROCESSED = Counter('campaign_kings_transcripts_total', 'Total transcripts processed')
REBUTTALS_TRIGGERED = Counter('campaign_kings_rebuttals_total', 'Total rebuttal suggestions triggered', ['category', 'source'])
SYSTEM_ERRORS = Counter('campaign_kings_errors_total', 'Total system exceptions', ['module'])
DB_OPERATIONS = Counter('campaign_kings_db_ops_total', 'Total database operations', ['operation'])

_server_started = False

def start_metrics_server(port=8000):
    global _server_started
    if not _server_started:
        try:
            # start_http_server is blocking, so we put it in a daemon thread if not already managed
            # But prometheus_client.start_http_server starts a thread internally? 
            # documentation says "Starts an HTTP server for prometheus metrics as a daemon thread."
            start_http_server(port)
            _server_started = True
            logger.info(f"Metrics server started on port {port}")
        except Exception as e:
            logger.error(f"Failed to start metrics server: {e}")
