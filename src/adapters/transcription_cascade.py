import logging
import time
import os
import sys

# Suppress stderr from whisper/torch if needed
import warnings
warnings.filterwarnings("ignore")

import whisper
from dataclasses import dataclass
from typing import Optional, Dict

from src.config.settings import settings

logger = logging.getLogger("Cascade")

@dataclass
class TranscriptionResult:
    text: str
    confidence: float
    provider: str
    latency_ms: float
    is_final: bool = True

class TranscriptionCascade:
    """
    Gestiona la transcripción usando una estrategia de cascada:
    1. Whisper Local (CPU) - Costo $0
    2. Deepgram API (Cloud) - Fallback si confianza es baja
    """
    
    def __init__(self, confidence_threshold: float = 0.8, model_name: str = "base"):
        self.threshold = confidence_threshold
        self.model_name = model_name
        self.whisper_model = None
        self.deepgram_client = None
        
        # Lazy loading to allow app start even if model loading takes time
        # But we trigger load in background or on first use.
        self._load_local_model()

    def _load_local_model(self):
        try:
            logger.info(f"Loading Whisper model: {self.model_name}...")
            start = time.time()
            self.whisper_model = whisper.load_model(self.model_name)
            logger.info(f"Whisper model loaded in {time.time() - start:.2f}s")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}")
            self.whisper_model = None

    def transcribe(self, audio_data: bytes, sample_rate: int = 16000) -> TranscriptionResult:
        """
        Procesa audio y retorna transcripción.
        Input: Raw PCM bytes (16-bit, mono)
        """
        start_time = time.time()
        
        # 1. Attempt Local Whisper
        if self.whisper_model:
            try:
                # Convert bytes to float32 numpy array
                import numpy as np
                audio_np = np.frombuffer(audio_data, dtype=np.int16).astype(np.float32) / 32768.0
                
                # Whisper expects 16kHz audio
                # Assuming audio_data comes from our pipeline which standardizes on 16k
                # If not, we should resample. For now assume compliance.
                
                # Transcribe
                # beam_size=1 -> greedy decoding (faster)
                # fp16=False -> crucial for CPU
                result = self.whisper_model.transcribe(
                    audio_np, 
                    language="es", 
                    fp16=False,
                    beam_size=1
                )
                
                text = result.get("text", "").strip()
                
                # Estimate confidence
                confidence = self._estimate_confidence(result)
                
                latency = (time.time() - start_time) * 1000
                
                logger.debug(f"Whisper: '{text}' (Conf: {confidence:.2f}, Time: {latency:.0f}ms)")
                
                # Decision Threshold
                if confidence >= self.threshold or not settings.deepgram_api_key:
                    # High confidence OR no API key fallback -> Accept Local
                    self._track_metrics("whisper_local", "success", latency)
                    return TranscriptionResult(text, confidence, "whisper_local", latency)
                
                logger.info(f"Low confidence ({confidence:.2f} < {self.threshold}). Fallback to Deepgram.")
                
            except Exception as e:
                logger.error(f"Whisper local failed: {e}")
                # Proceed to fallback
        
        # 2. Fallback to Deepgram
        return self._fallback_deepgram(audio_data, start_time)

    def _estimate_confidence(self, result: Dict) -> float:
        """
        Whisper no da un score de confianza global simple.
        Usamos `avg_logprob` de los segmentos y `no_speech_prob`.
        """
        segments = result.get("segments", [])
        if not segments:
            return 0.0
            
        # Average log probability of segments
        avg_logprob = sum(s.get("avg_logprob", -1.0) for s in segments) / len(segments)
        
        # Probability score (exp(logprob))
        # logprob of 0 = prob 1. logprob of -1 = prob 0.36
        prob = pow(2.71828, avg_logprob)
        
        # Penalize if no_speech_prob is high
        no_speech = sum(s.get("no_speech_prob", 0.0) for s in segments) / len(segments)
        
        final_score = prob * (1.0 - no_speech)
        
        # Penalize short text?
        if len(result.get("text", "")) < 5:
            final_score *= 0.5
            
        return final_score

    def _fallback_deepgram(self, audio_data: bytes, start_time: float) -> TranscriptionResult:
        if not self.deepgram_client:
            # Init sync client if needed - but our deepgram logic is mostly async via WS normally.
            # Here we might need a synchronous HTTP call or rely on existing adapters.
            # SINCE `transcribe` here is called probably from a thread or sync context?
            # Or is it async?
            # Let's check usage requirements. 
            pass
            
        # For Phase 2 M7, the plan implies sticking to local mostly. 
        # Deepgram fallback via HTTP implementation:
        try:
            import requests # Lazy import
            api_key = settings.deepgram_api_key.get_secret_value()
            if not api_key:
                 return TranscriptionResult("", 0.0, "none", 0.0)

            url = settings.deepgram_url.replace("wss://", "https://").split("?")[0] # Fix URL for HTTP
            # Use listen/prerecorded or listen/stream? 
            # For short chunks, /v1/listen is mostly for streaming sockets or prerecorded.
            # Prerecorded URL: https://api.deepgram.com/v1/listen
            
            headers = {
                "Authorization": f"Token {api_key}",
                "Content-Type": "audio/wav" # or raw
            }
            
            # We need to wrap raw bytes in wav container likely, or use application/octet-stream with params
            # Deepgram raw: encoding=linear16&sample_rate=16000
            params = {
                "model": "nova-2",
                "language": "es",
                "encoding": "linear16",
                "sample_rate": 16000
            }
            
            resp = requests.post("https://api.deepgram.com/v1/listen", headers=headers, params=params, data=audio_data, timeout=5)
            resp.raise_for_status()
            data = resp.json()
            
            # Parse result
            transcript = data['results']['channels'][0]['alternatives'][0]['transcript']
            confidence = data['results']['channels'][0]['alternatives'][0]['confidence']
            
            latency = (time.time() - start_time) * 1000
            self._track_metrics("deepgram_http", "success", latency)
            
            # Track Cost
             # Duration in mins * rate
            duration_min = len(audio_data) / (32000 * 60) # 16k * 2 bytes
            cost = duration_min * 0.0043 # Nova-2 cost approx
            self._track_cost("deepgram", cost)
            
            return TranscriptionResult(transcript, confidence, "deepgram", latency)
            
        except Exception as e:
            logger.error(f"Deepgram Fallback failed: {e}")
            return TranscriptionResult("", 0.0, "error", (time.time() - start_time) * 1000)

    def _track_metrics(self, provider, status, latency):
        try:
            from src.utils.metrics import transcription_requests_total, transcription_latency_seconds
            transcription_requests_total.labels(provider=provider, status=status).inc()
            transcription_latency_seconds.labels(provider=provider).observe(latency / 1000.0)
        except:
            pass

    def _track_cost(self, service, amount):
        try:
            from src.utils.metrics import api_cost_usd
            api_cost_usd.labels(service=service).inc(amount)
        except:
            pass
