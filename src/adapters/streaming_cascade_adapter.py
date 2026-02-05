import asyncio
import numpy as np
import logging
import time
from typing import AsyncIterator, Callable, Optional
from dataclasses import dataclass

from src.adapters.transcription_cascade import TranscriptionCascade

@dataclass
class CascadeConfig:
    # No used directly by Cascade logic but kept for interface compatibility
    api_key: str = "" 
    url: str = ""

class CascadeStreamingClient:
    """
    Simula un cliente de streaming (como DeepgramWSClient) pero 
    usa internamente TranscriptionCascade (Whisper Local / Fallback).
    
    Implementa un VAD básico (Energy/RMS) para cortar chunks de audio
    y enviarlos a transcribir.
    """

    def __init__(
        self, 
        cfg: CascadeConfig,
        *,
        label: str,
        on_transcript: Callable[[str, float, Optional[str]], None],
        log: Callable[[str], None]
    ):
        self.cfg = cfg
        self.label = label 
        self.on_transcript = on_transcript
        self.log = log
        
        # Internal Cascase
        self.cascade = TranscriptionCascade()
        
        # VAD Parameters
        self.sample_rate = 16000
        self.vad_threshold = 0.01 # Adjusted for normalized float32
        self.min_silence_duration = 0.5 # seconds
        self.max_buffer_duration = 10.0 # seconds force cut
        self.min_buffer_duration = 1.0 # seconds minimum to transcribe

    async def run_streaming_session(
        self,
        audio_iter: AsyncIterator[bytes],
        stop_event: asyncio.Event,
        **kwargs # Ignore extra args from Deepgram interface
    ) -> None:
        self.log(f"[{self.label}] Cascade Streaming (Whisper) iniciado.")
        
        buffer = bytearray()
        silence_start_time = None
        
        async for chunk in audio_iter:
            if stop_event.is_set():
                break
                
            if not chunk:
                continue
                
            buffer.extend(chunk)
            
            # VAD / Chunking Logic
            is_silence = self._is_silence(chunk)
            current_time = time.time()
            buffer_duration = len(buffer) / (self.sample_rate * 2) # 2 bytes per sample (int16)
            
            should_cut = False
            
            if is_silence:
                if silence_start_time is None:
                    silence_start_time = current_time
                elif (current_time - silence_start_time) >= self.min_silence_duration:
                    if buffer_duration >= self.min_buffer_duration:
                        should_cut = True
            else:
                silence_start_time = None
                
            # Force cut if too long
            if buffer_duration >= self.max_buffer_duration:
                should_cut = True
                
            if should_cut:
                # Process buffer
                await self._process_buffer(bytes(buffer))
                buffer = bytearray()
                silence_start_time = None
                
    async def _process_buffer(self, audio_data: bytes):
        if not audio_data:
            return

        # Run in executor to avoid blocking asyncio loop with CPU bound Whisper
        loop = asyncio.get_running_loop()
        try:
            result = await loop.run_in_executor(None, self.cascade.transcribe, audio_data)
            
            if result.text.strip():
                # self.log(f"[{self.label}] Transcript: {result.text}")
                self.on_transcript(result.text, result.confidence, "unknown")
                
        except Exception as e:
            self.log(f"[{self.label}] Error transcribing: {e}")

    def _is_silence(self, chunk: bytes) -> bool:
        """Calculate RMS of chunk to detect silence"""
        try:
            # Convert to numpy for fast RMS
            data = np.frombuffer(chunk, dtype=np.int16).astype(np.float32) / 32768.0
            rms = np.sqrt(np.mean(data**2))
            return rms < self.vad_threshold
        except Exception:
            return False
