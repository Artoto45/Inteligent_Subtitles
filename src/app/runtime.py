# src/app/runtime.py
from __future__ import annotations

import asyncio
import json
import os
import signal
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from src.config.settings import settings

from src.utils.logging_config import setup_logging

logger = setup_logging("Runtime")

def load_config() -> dict:
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def log_stderr(msg: str) -> None:
    logger.info(msg)


def caption_stdout(msg: str) -> None:
    # Contrato overlay: una línea por caption (overlay lee sys.stdin line-by-line)
    print(msg, file=sys.stdout, flush=True)


@dataclass(frozen=True)
class StreamSpec:
    label: str                 # "client" | "agent"
    device_substr: str         # "Voicemeeter Out B1" | "Microphone"
    prefix: str                # ">>>" | "###"


from src.ai.rebuttal_engine import RebuttalEngine
from src.ai.sentiment import LocalSentiment
from src.ai.economics import NetProfitEngine

# Missing Imports
from session_manager import SessionManager
import monitor
from voicemeeter_controller import VoicemeeterController
from src.adapters.deepgram_ws import DeepgramWSClient, DeepgramConfig
from src.adapters.streaming_cascade_adapter import CascadeStreamingClient, CascadeConfig # Adapter added
from src.adapters.audio_capture import SoundDeviceCapture, AudioCaptureConfig

class AppRuntime:
    def __init__(self, config: dict):
        # 1. Configurar DB Mode
        import database
        mode = config.get("mode", settings.mode) # Default from settings if not in config
        database.set_db_mode(mode)
        
        self.config = config
        self.session = SessionManager()
        self.stop_event = asyncio.Event()
        self.rebuttal_engine = RebuttalEngine()
        self.local_sentiment = LocalSentiment()  # v12.1: Local Sentiment Adapter
        self.call_stop_event = asyncio.Event() 
        self.call_stop_event.set() # Inicialmente IDLE (Stop)
        
        # v12.2: Cost Tracking Engine
        self.profit_engine = NetProfitEngine()
        
        # Voicemeeter controller (opcional)
        self.vm_ctrl = VoicemeeterController(config) # TODO: Migrate VM control to use settings potentially

        # Deepgram
        # PRIORITY: Settings (Env Var) > Config.json
        api_key = settings.deepgram_api_key.get_secret_value()
        
        # Fallback to config.json if Env Var is placeholder (during migration/dev)
        if api_key == "DEEPGRAM_API_KEY" or not api_key:
             log_stderr("[WARN] Using config.json for API Key (Testing Mode)")
             api_key = config.get("deepgram_api_key")

        if not api_key:
            raise RuntimeError("Falta DEEPGRAM_API_KEY en entorno (.env) o config.json.")

        # Configuración STT (Contrato fijo o desde config)
        deepgram_url = config.get("deepgram_url", settings.deepgram_url)
            
        self.dg_cfg = DeepgramConfig(api_key=api_key, url=deepgram_url)

        vm_cfg = (config or {}).get("voicemeeter", {})
        self.streams = [
            StreamSpec(
                label="client",
                device_substr=vm_cfg.get("client_device_name_substr", "Voicemeeter Out B1"),
                prefix=">>>",
            ),
            StreamSpec(
                label="agent",
                device_substr=vm_cfg.get("agent_device_name_substr", "Microphone"),
                prefix="###",
            ),
        ]

    def request_stop(self) -> None:
        self.stop_event.set()
        self.call_stop_event.set()

    async def run(self) -> None:
        # 1) monitor visual (mantiene session.is_active())
        monitor_task = asyncio.create_task(monitor.monitor_loop(self.session, interval=1.5))

        # 2) voicemeeter connect + idle patch
        if self.vm_ctrl.available():
            if self.vm_ctrl.connect():
                self.vm_ctrl.apply_idle_patch()
                self.vm_ctrl.debug_print_labels()

        # 3) watcher de sesión para aplicar patches VM cuando cambia estado
        patch_task = asyncio.create_task(self._voicemeeter_patch_watcher())

        # 4) lanzar pipelines STT (client/agent)
        stream_tasks = [
            asyncio.create_task(self._run_pipeline(spec))
            for spec in self.streams
        ]

        try:
            await asyncio.wait(
                {monitor_task, patch_task, *stream_tasks},
                return_when=asyncio.FIRST_EXCEPTION,
            )
        finally:
            self.request_stop()
            for t in stream_tasks:
                t.cancel()
            patch_task.cancel()
            monitor_task.cancel()
            await asyncio.gather(*stream_tasks, patch_task, monitor_task, return_exceptions=True)

            if self.vm_ctrl.available():
                self.vm_ctrl.disconnect()

    async def _voicemeeter_patch_watcher(self) -> None:
        last_state = False
        while not self.stop_event.is_set():
            state = self.session.is_active()
            if state != last_state:
                if state:
                    log_stderr("[Voicemeeter] CALL -> apply_call_patch() & START Deepgram")
                    self.call_stop_event.clear() # Permitir streaming
                    self.vm_ctrl.apply_call_patch()
                    
                    # Phase 18: Reset Context on new call
                    self.rebuttal_engine.reset_context()
                else:
                    log_stderr("[Voicemeeter] IDLE -> apply_idle_patch() & STOP Deepgram")
                    self.call_stop_event.set() # Detener streaming actual
                    self.vm_ctrl.apply_idle_patch()
                last_state = state
            await asyncio.sleep(0.25)

    async def _run_pipeline(self, spec: StreamSpec) -> None:
        """
        Conecta a Deepgram SOLO si session.is_active() (Smart Streaming)
        """
        cap_cfg = AudioCaptureConfig(device_name_substr=spec.device_substr)
        capture = SoundDeviceCapture(cap_cfg, label=spec.label, log=log_stderr)

        def on_transcript(text: str, confidence: float, sentiment: Optional[str] = None) -> None:
            # Contrato overlay: salida limpia a stdout
            # SOLO mostrar subtítulos del CLIENTE en pantalla (User Request)
            
            suggestion = None
            suggestion_id = None
            ai_result = None
            # local_sentiment = sentiment  # Default to Deepgram's value, overwritten for client

            # v12.1: Local Sentiment Analysis (Applied to ALL speakers now, replacing Deepgram)
            sentiment_result = self.local_sentiment.analyze(text)
            local_sentiment = sentiment_result["label"]
            
            if spec.label == "agent":
                # Phase 18: Feed Agent speech to context
                self.rebuttal_engine.add_context("agent", text)
                log_stderr(f"[Sentiment] Agent: {local_sentiment} (Score: {sentiment_result['score']:.2f})")
            
            if spec.label == "client":
                # Phase 18: Feed Client speech to context logic
                self.rebuttal_engine.add_context("client", text)
                
                log_stderr(f"[Sentiment] Client: {local_sentiment} (Score: {sentiment_result['score']:.2f})")

                # PROTOCOL: Split View Overlay
                caption_stdout(f"TRANSCRIPT: {text}") 
                
                # DEBUG LOG: Verify text reached AI
                log_stderr(f"[Transcript] Client: '{text}' (Conf: {confidence:.2f})")
                
                # AI PROCESSING (Now with local sentiment)
                ai_result = self.rebuttal_engine.process(text, sentiment=local_sentiment)
                if ai_result:
                    suggestion = ai_result["suggestion"]
                    suggestion_id = ai_result["id"]
                    source = ai_result.get("source", "explicit")
                    log_stderr(f"[AI] Sugerencia {source} detectada: {suggestion_id}")
                    
                    # PROTOCOL: Send Suggestion
                    caption_stdout(f"SUGGESTION: {suggestion}")
            
            # Guardado en DB (Contexto/Estadísticas - SIEMPRE)
            # v11 OAM Upgrade: Passing full metadata
            # v12.1 FIX: Use local_sentiment for client (Deepgram returns "unknown")
            final_sentiment = local_sentiment # Always use local now
            # 3. Save to DB (SessionManager)
            prediction_event = self.session.save_transcription(
                text,
                confidence=confidence,
                speaker=spec.label,
                sentiment=final_sentiment,
                suggestion=suggestion,
                suggestion_id=suggestion_id,
                category=ai_result.get("category") if ai_result else None,
                source=ai_result.get("source") if ai_result else None,
                matched_pattern=ai_result.get("matched_pattern") if ai_result else None
            )
            
            # Broadcase Prediction to Overlay if available
            if prediction_event:
                caption_stdout(json.dumps(prediction_event))
            
            # v12.2: Real-time Cost Tracking
            # Estimate audio duration from word count (~150 words/min = 2.5 words/sec)
            word_count = len(text.split())
            estimated_seconds = max(1, word_count / 2.5)  # At least 1 second per utterance
            self.profit_engine.log_cost(audio_seconds=estimated_seconds)

        # Iniciamos el cliente pero la URL puede necesitar ajuste dinámico
        # dg = DeepgramWSClient(self.dg_cfg, label=spec.label, on_transcript=on_transcript, log=log_stderr)
        
        # Using Cascade Adapter for Cost Optimization
        cascade_cfg = CascadeConfig(api_key=self.dg_cfg.api_key, url=self.dg_cfg.url)
        dg = CascadeStreamingClient(cascade_cfg, label=spec.label, on_transcript=on_transcript, log=log_stderr)

        while not self.stop_event.is_set():
            # Espera pasiva hasta que haya llamada
            if not self.session.is_active():
                await asyncio.sleep(0.4)
                continue

            # Llamada detectada: Iniciar Streaming con RATE correcto
            # 1. Detectar rate real del dispositivo (SoundDeviceCapture lo hace internamente, pero necesitamos saberlo antes de conectar WS)
            #    Para simplificar sin romper abstracción, forzamos una detección o permitimos que WSClient actualice su URL.
            #    Mejor estrategia rápida: Le pedimos a 'capture' que detecte y nos diga.
            
            # Hack simple para V2: Forzar detección
            capture._find_device()
            real_rate = capture._detect_samplerate()
            
            # Actualizar URL de Deepgram con el rate real
            new_url = self.config.get("deepgram_url", "wss://api.deepgram.com/v1/listen?model=nova-2&language=en&encoding=linear16")
            # Asegurar que no tenga ya params duplicados si vienen de config
            if "?" not in new_url: new_url += "?"
            
            final_url = f"{new_url}&sample_rate={real_rate}&channels=1"
            
            # Crear nueva config temporal con la URL correcta
            session_dg_cfg = DeepgramConfig(api_key=self.dg_cfg.api_key, url=final_url)
            
            # Re-instanciar cliente ligero o inyectar config (DeepgramWSClient es ligero)
            session_dg = DeepgramWSClient(session_dg_cfg, label=spec.label, on_transcript=on_transcript, log=log_stderr)
            
            log_stderr(f"[{spec.label}] Configurado Deepgram URL para {real_rate}Hz")

            audio_iter = capture.frames(self.stop_event)
            # Use call_stop_event to ensure session ends when call ends (forcing new detection next time)
            await session_dg.run_streaming_session(audio_iter, self.call_stop_event)

            # Pausa breve si termina la sesión streaming
            await asyncio.sleep(0.3)


async def amain() -> None:
    config = load_config()
    runtime = AppRuntime(config)

    loop = asyncio.get_running_loop()

    def _sig_handler():
        log_stderr("[Runtime] Señal de salida recibida. Cerrando...")
        runtime.request_stop()

    # Manejo de Ctrl+C / SIGTERM
    try:
        loop.add_signal_handler(signal.SIGINT, _sig_handler)
        loop.add_signal_handler(signal.SIGTERM, _sig_handler)
    except NotImplementedError:
        pass

    await runtime.run()


def main() -> None:
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
