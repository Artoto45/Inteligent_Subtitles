# src/adapters/audio_capture.py
from __future__ import annotations

import asyncio
import sys
from dataclasses import dataclass
from typing import AsyncIterator, Callable, Optional

import sounddevice as sd


@dataclass(frozen=True)
class AudioCaptureConfig:
    device_name_substr: str
    blocksize: int = 4096
    dtype: str = "int16"
    prefer_channels: tuple[int, ...] = (1, 2)  # luego max_channels
    fallback_samplerate: int = 16000


class SoundDeviceCapture:
    """
    Encuentra device por substring (como tu find_device actual)
    Abre InputStream intentando 1ch -> 2ch -> max_input_channels
    Produce bytes (PCM linear16) por un async iterator.
    """

    def __init__(self, cfg: AudioCaptureConfig, *, label: str, log: Callable[[str], None]):
        self.cfg = cfg
        self.label = label
        self.log = log

        self.device_index: Optional[int] = None
        self.max_channels: int = 1
        self.samplerate: int = cfg.fallback_samplerate
        self.channels: int = 1

    def _find_device(self) -> Optional[int]:
        target = self.cfg.device_name_substr.lower()
        self.log(f"[{self.label}] Buscando dispositivo '{self.cfg.device_name_substr}'...")
        try:
            devices = sd.query_devices()
            for i, dev in enumerate(devices):
                name = (dev.get("name") or "").lower()
                max_in = int(dev.get("max_input_channels") or 0)
                if target in name and max_in > 0:
                    self.device_index = i
                    self.max_channels = max_in
                    self.log(f"[{self.label}] -> Encontrado: {dev.get('name')} (ID {i}), max_in={max_in}")
                    return i
            self.log(f"[{self.label}] NO se encontró dispositivo.")
            return None
        except Exception as e:
            self.log(f"[{self.label}] Error listando dispositivos: {e}")
            return None

    def _detect_samplerate(self) -> int:
        if self.device_index is None:
            return self.cfg.fallback_samplerate
        try:
            info = sd.query_devices(self.device_index, "input")
            # Force 16000Hz for ML compatibility (Whisper/Deepgram prefer this)
            # PortAudio/SoundDevice usually handles resampling if device is 48k
            return 16000
            # sr = int(info.get("default_samplerate") or self.cfg.fallback_samplerate)
            # return sr
        except Exception:
            return self.cfg.fallback_samplerate

    async def frames(self, stop_event: asyncio.Event) -> AsyncIterator[bytes]:
        """
        Async iterator: produce chunks de audio (bytes).
        Si no hay device, espera y reintenta.
        """
        loop = asyncio.get_event_loop()
        # Increased maxsize to prevent crashes during network jitter
        queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=500)

        def callback(indata, frames, time, status):
            if status:
                self.log(f"[{self.label}] Audio status: {status}")
            try:
                loop.call_soon_threadsafe(queue.put_nowait, indata.copy().tobytes())
            except asyncio.QueueFull:
                # Drop frame if queue is full - preventing crash
                pass 
            except Exception:
                pass

        while not stop_event.is_set():
            if self.device_index is None:
                self._find_device()
                if self.device_index is None:
                    await asyncio.sleep(1.0)
                    continue

            # samplerate
            self.samplerate = self._detect_samplerate()
            self.log(f"[{self.label}] samplerate detectado: {self.samplerate}Hz")

            # intenta abrir stream en orden: prefer_channels y luego max_channels
            options = list(self.cfg.prefer_channels) + [self.max_channels]
            # elimina duplicados/invalidos
            seen = set()
            options = [c for c in options if c > 0 and not (c in seen or seen.add(c))]

            stream = None
            last_err = None
            for ch in options:
                try:
                    self.log(f"[{self.label}] Intentando stream: {self.samplerate}Hz, {ch}ch")
                    stream = sd.InputStream(
                        device=self.device_index,
                        channels=ch,
                        samplerate=self.samplerate,
                        callback=callback,
                        blocksize=self.cfg.blocksize,
                        dtype=self.cfg.dtype,
                    )
                    stream.start()
                    self.channels = ch
                    self.log(f"[{self.label}] Stream OK ({ch}ch).")
                    break
                except Exception as e:
                    last_err = e
                    self.log(f"[{self.label}] Falló {ch}ch: {e}")
                    if stream:
                        try:
                            stream.close()
                        except Exception:
                            pass
                    stream = None
                    await asyncio.sleep(0.35)

            if stream is None:
                self.log(f"[{self.label}] FATAL: no se pudo abrir audio. Último error: {last_err}")
                # resetea device y reintenta más tarde
                self.device_index = None
                await asyncio.sleep(2.0)
                continue

            # Produce frames mientras el stream viva
            try:
                with stream:
                    while not stop_event.is_set():
                        chunk = await queue.get()
                        yield chunk
            except Exception as e:
                self.log(f"[{self.label}] Error capturando audio: {e}")
            finally:
                try:
                    stream.close()
                except Exception:
                    pass
                self.log(f"[{self.label}] Stream cerrado.")
                # fuerza reconexión limpia
                self.device_index = None
                await asyncio.sleep(0.5)
