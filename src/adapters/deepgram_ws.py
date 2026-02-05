# src/adapters/deepgram_ws.py
from __future__ import annotations

import asyncio
import json
import random
import sys
from dataclasses import dataclass
from typing import AsyncIterator, Callable, Optional

import websockets


@dataclass(frozen=True)
class DeepgramConfig:
    api_key: str
    url: str
    # Si quieres, puedes parametrizar más cosas: model, language, etc.


class DeepgramWSClient:
    """
    Cliente WS robusto para Deepgram:
      - Conecta
      - Envía audio (bytes)
      - Recibe mensajes JSON
      - Llama a callbacks con transcript/confidence
      - Soporta cancelación limpia y reconexión con backoff + jitter
    """

    def __init__(
        self,
        cfg: DeepgramConfig,
        *,
        label: str,
        on_transcript: Callable[[str, float, Optional[str]], None],
        log: Callable[[str], None],
    ):
        self.cfg = cfg
        self.label = label
        self.on_transcript = on_transcript
        self.log = log

    async def run_streaming_session(
        self,
        audio_iter: AsyncIterator[bytes],
        stop_event: asyncio.Event,
        *,
        keepalive_seconds: float = 1.5,
        max_backoff_seconds: float = 20.0,
    ) -> None:
        """
        Se mantiene intentando mientras stop_event no esté seteado.
        Cuando conecta, lanza tasks:
          - sender: itera audio_iter y envía frames
          - receiver: parsea JSON y llama on_transcript
          - keepalive: manda silencio si no hay tráfico (opcional)
        """
        headers = {"Authorization": f"Token {self.cfg.api_key}"}

        backoff = 1.0
        while not stop_event.is_set():
            try:
                # Use additional_headers for compatibility with installed websockets version
                async with websockets.connect(self.cfg.url, additional_headers=headers) as ws:
                    self.log(f"[{self.label}] Deepgram conectado.")

                    sender_task = asyncio.create_task(self._sender(ws, audio_iter, stop_event))
                    receiver_task = asyncio.create_task(self._receiver(ws, stop_event))
                    keepalive_task = asyncio.create_task(self._keepalive(ws, stop_event, keepalive_seconds))

                    done, pending = await asyncio.wait(
                        {sender_task, receiver_task, keepalive_task},
                        return_when=asyncio.FIRST_EXCEPTION,
                    )

                    # Propaga excepción si ocurrió
                    for t in done:
                        exc = t.exception()
                        if exc:
                            raise exc

                    # Si alguno terminó normal, cancelamos los demás
                    for t in pending:
                        t.cancel()
                        await asyncio.gather(t, return_exceptions=True)

                # Si sale del context manager sin excepción, resetea backoff
                backoff = 1.0

            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.log(f"[{self.label}] WS error: {type(e).__name__}: {e}")
                if stop_event.is_set():
                    break

                # backoff con jitter
                jitter = random.uniform(0.0, 0.35 * backoff)
                sleep_s = min(max_backoff_seconds, backoff + jitter)
                self.log(f"[{self.label}] Reintentando en {sleep_s:.2f}s...")
                await asyncio.sleep(sleep_s)
                backoff = min(max_backoff_seconds, backoff * 1.7)

    async def _sender(self, ws, audio_iter: AsyncIterator[bytes], stop_event: asyncio.Event) -> None:
        async for chunk in audio_iter:
            if stop_event.is_set():
                break
            if chunk:
                try:
                    await ws.send(chunk)
                except OSError:
                    # Connection likely closed or invalid argument during shutdown
                    break
                except Exception:
                    break

    async def _receiver(self, ws, stop_event: asyncio.Event) -> None:
        async for message in ws:
            if stop_event.is_set():
                break
            try:
                data = json.loads(message)
            except Exception:
                continue

            # Deepgram: channel.alternatives[0].transcript + confidence
            channel = data.get("channel")
            if not isinstance(channel, dict):
                continue

            alts = channel.get("alternatives") or []
            if not alts:
                continue

            alt0 = alts[0] or {}
            transcript = (alt0.get("transcript") or "").strip()
            confidence = float(alt0.get("confidence") or 0.0)
            
            # Sentiment extraction (Deepgram API with sentiment=true)
            sentiment = "unknown"
            
            # Option 1: Sentiments object (when sentiment=true is enabled)
            sentiments = data.get("sentiments")
            if sentiments and isinstance(sentiments, dict):
                avg = sentiments.get("average")
                if avg and isinstance(avg, dict):
                    sentiment = avg.get("sentiment", "unknown")
            
            # Option 2: Direct on alternative (fallback)
            if sentiment == "unknown":
                sentiment = alt0.get("sentiment", "unknown")

            if transcript:
                self.on_transcript(transcript, confidence, sentiment)

    async def _keepalive(self, ws, stop_event: asyncio.Event, keepalive_seconds: float) -> None:
        """
        Mantiene viva la sesión enviando frames silenciosos.
        """
        silence = b"\x00" * 2048  # pequeño “nudge”
        while not stop_event.is_set():
            await asyncio.sleep(keepalive_seconds)
            try:
                await ws.send(silence)
            except Exception:
                return
