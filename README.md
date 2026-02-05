# Campaign Kings - OAM Intelligent Subtitling System

## Overview
This system provides real-time intelligent subtitling and suggestions for Vicidial agents. It uses Deepgram for speech-to-text, OpenAI for semantic analysis, and a custom Rebuttal Engine to guide agents during calls.

## v1.1.0 Features (OAM Adaptation)
- **Real-time Subtitling**: Low-latency transcription from microphone and system audio.
- **Intelligent Rebuttals**: 3-layer detection (Regex, Implicit, Semantic) to suggest answers.
- **Metrics & Monitoring**: Prometheus metrics on port 9090 and structured logging.
- **Resilience**: Auto-retry logic for network and database operations.
- **Hot-Reload**: Update rebuttal rules without restarting the app.

## Prerequisites
- Windows OS
- Python 3.10+
- Voicemeeter (Banana/Potato) configured.
- Chrome Extension (loaded in browser).

## Installation

1. **Install Dependencies**:
   The `launcher.py` script will automatically install missing dependencies.
   ```bash
   pip install -r requirements.txt
   ```

2. **Configuration**:
   Copy `.env.example` to `.env` and fill in your keys:
   ```ini
   DEEPGRAM_API_KEY=your_key
   OPENAI_API_KEY=your_key
   ```

## Usage

### 1. Operation Mode (Normal)
Run the launcher to start the full stack (Audio, Dashboard, Gateway, Overlay):
```bash
python launcher.py
```

### 2. Simulation / Testing
Run tests to verify system health:
```bash
# Quick Health Check
python check_health.py

# Run Full Test Suite
python -m pytest
```

### 3. Monitoring
- **Logs**: Check `logs/campaign_kings.log` and `logs/errors.log`.
- **Metrics**: Access `http://localhost:9090` for Prometheus metrics.

## Architecture
- **Core**: `src/app/runtime.py` (Orchestrator)
- **AI**: `src/ai/rebuttal_engine.py` (Logic) & `src/ai/semantic_engine.py` (LLM)
- **Data**: `database.py` (SQLite `intel_subs.db`)
- **UI**: `overlay_captions.py` (Tkinter) & `dashboard.py` (Streamlit)

## License
Proprietary software. All rights reserved.
