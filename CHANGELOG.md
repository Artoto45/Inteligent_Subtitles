# Changelog

All notable changes to this project will be documented in this file.

## [1.1.0] - 2026-02-04

### Added
- **Structured Logging**: Replaced `print` with a robust logging system (`src/utils/logging_config.py`). Logs are rotated and formatted.
- **Metrics**: Added Prometheus metrics server on port 9090 (`src/utils/metrics.py`). Tracks active sessions, transcripts, and errors.
- **Health Checks**: Added self-diagnostic system (`check_health.py` and `src/utils/health.py`) to verify DB, Deepgram, and OpenAI connectivity.
- **Retry Logic**: Added `@retry_operation` decorator to handle transient network and database failures automatically.
- **Testing Suite**: Added comprehensive `pytest` suite with unit and integration tests (`tests/`).

### Changed
- **Security**: Migrated credential management to `.env` file using Pydantic Settings. Removed hardcoded keys from `config.json`.
- **Architecture**: Refactored `runtime.py` and `session_manager.py` to support dependency injection and better separation of concerns.
- **Installation**: Updated `auto_installer.py` and `requirements.txt` to include `pydantic-settings` and `prometheus_client`.

### Fixed
- Fixed `KeyError` in `config.json` loader by implementing a robust `Settings` class fallback.
- Resolved `sqlite3.OperationalError` (database locked) issues with retry logic.
