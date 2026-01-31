import os
import sys
import asyncio
import json
import threading
import queue
import time
from dotenv import load_dotenv

import sounddevice as sd
import numpy as np
import websockets

# Cargar variables de entorno
load_dotenv()

# --- CARGAR CONFIGURACIÓN ---
def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print("Advertencia: config.json no encontrado, usando valores por defecto.", file=sys.stderr)
        return {}

CONFIG = load_config()

# Configuración Global
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY") or CONFIG.get("DEEPGRAM_API_KEY")
if not DEEPGRAM_API_KEY or "TU_CLAVE" in DEEPGRAM_API_KEY or "TU_API_KEY" in DEEPGRAM_API_KEY:
    print("ERROR CRÍTICO: No se ha configurado la API Key de Deepgram.", file=sys.stderr)
    print("Por favor, crea un archivo .env con DEEPGRAM_API_KEY=tu_clave", file=sys.stderr)
    sys.exit(1)

# Construir URL
HOST = "wss://api.deepgram.com"
MODEL = CONFIG.get("deepgram_model", "nova-3")
LANG = CONFIG.get("language", "es")
SMART = "true" if CONFIG.get("smart_format", True) else "false"
ENCODING = CONFIG.get("encoding", "linear16")
RATE = CONFIG.get("sample_rate", 16000)

DEEPGRAM_URL = f"{HOST}/v1/listen?model={MODEL}&smart_format={SMART}&language={LANG}&encoding={ENCODING}&sample_rate={RATE}"

# Cola de Thread-Safe
audio_queue = asyncio.Queue()
loop = None # Se inicializará en main

def get_input_device_index():
    """Busca el índice del dispositivo de entrada configurado."""
    search_term = CONFIG.get("audio_device_search_term", "Voicemeeter")
    print(f"Buscando dispositivo de audio que contenga: '{search_term}'", file=sys.stderr)
    
    devices = sd.query_devices()
    found_idx = None
    
    for idx, device in enumerate(devices):
        # Filtramos solo dispositivos de entrada (max_input_channels > 0)
        if device['max_input_channels'] > 0:
            name = device['name']
            if search_term.lower() in name.lower():
                found_idx = idx
                print(f"-> Dispositivo encontrado: {name}", file=sys.stderr)
                break
    
    if found_idx is None:
        print(f"-> No se encontró '{search_term}', usando dispositivo por defecto.", file=sys.stderr)
        return None 
    
    return found_idx

def audio_callback(indata, frames, time_info, status):
    """Callback de sounddevice."""
    if status:
        print(f"Status Audio: {status}", file=sys.stderr)
    
    # Conversión a Int16
    audio_data = (indata * 32767).astype(np.int16).tobytes()
    
    if loop:
        loop.call_soon_threadsafe(audio_queue.put_nowait, audio_data)

async def sender(ws):
    """Envía audio a Deepgram."""
    try:
        while True:
            data = await audio_queue.get()
            await ws.send(data)
    except websockets.exceptions.ConnectionClosed:
        pass # Salida limpia
    except Exception as e:
        print(f"Error en sender: {e}", file=sys.stderr)

import session_manager

# ... (Previous imports)

# Inicializar Manager Global
session = session_manager.SessionManager()

# ... (Configuration loading)

async def receiver(ws):
    """Recibe transcripciones."""
    try:
        async for msg in ws:
            res = json.loads(msg)
            
            # Ignorar metadata
            if "type" in res and res["type"] == "Metadata":
                 continue

            channel = res.get("channel")
            if channel:
                alternatives = channel.get("alternatives", [])
                if alternatives:
                    alt = alternatives[0]
                    transcript = alt.get("transcript", "")
                    confidence = alt.get("confidence", 1.0)
                    
                    if transcript:
                        # Guardar en base de datos
                        session.save_transcription(transcript, confidence)
                        
                        # Enviar al overlay
                        print(transcript) 
                        sys.stdout.flush()
    except websockets.exceptions.ConnectionClosed:
        print("Conexión cerrada en receiver.", file=sys.stderr)

async def run_session():
    """Mantiene una sesión de streaming activa."""
    extra_headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}
    
    print(f"Conectando a {DEEPGRAM_URL}...", file=sys.stderr)
    try:
        async with websockets.connect(DEEPGRAM_URL, additional_headers=extra_headers) as ws:
            print("Conexión establecida.", file=sys.stderr)
            await asyncio.gather(sender(ws), receiver(ws))
    except Exception as e:
        print(f"Error de conexión WebSocket: {e}", file=sys.stderr)
        raise e # Relanzar para que el bucle de reintento lo capture

import monitor

async def main_loop():
    """Bucle principal con reconexión y monitoreo."""
    
    # Iniciar tarea de monitoreo visual en paralelo
    monitor_task = asyncio.create_task(monitor.monitor_loop(session, interval=1.5))
    
    while True:
        try:
            await run_session()
        except Exception:
            print("Intentando reconectar en 3 segundos...", file=sys.stderr)
            await asyncio.sleep(3)
        else:
            await asyncio.sleep(1)


if __name__ == '__main__':
    # Configurar Loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
import visual_extractor

# ...

if __name__ == '__main__':
    # Configurar Loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # --- GESTION DE SESIÓN ---
    print("\n" + "="*40, file=sys.stderr)
    
    # Intento 1: Detección Visual
    print("Buscando Vicidial en pantalla...", file=sys.stderr)
    detected_id = visual_extractor.get_vicidial_context()
    
    if detected_id:
        print(f"¡CONTEXTO DETECTADO! -> {detected_id}", file=sys.stderr)
        session_id = session.start_new_session(detected_id)
    else:
        # Fallback manual
        custom_id = input("No se detectó Vicidial. Ingrese CÓDIGO (o Enter): ").strip()
        session_id = session.start_new_session(custom_id if custom_id else None)
        
    print(f"Sesión activa: {session_id}", file=sys.stderr)
    print("="*40 + "\n", file=sys.stderr)
    # -------------------------

    # Configurar Audio
    device_idx = get_input_device_index()
    
    try:
        with sd.InputStream(
            device=device_idx,
            channels=1, 
            samplerate=RATE, 
            callback=audio_callback
        ):
            print("Capturando audio... ", file=sys.stderr)
            loop.run_until_complete(main_loop())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Error fatal iniciando audio: {e}", file=sys.stderr)
    finally:
        # Mostrar resumen al cerrar
        stats = session.get_summary_stats()
        print("\n" + "="*40, file=sys.stderr)
        print("RESUMEN DE SESIÓN:", file=sys.stderr)
        print(f"ID: {session_id}", file=sys.stderr)
        print(f"Frases capturadas: {stats.get('total_phrases', 0)}", file=sys.stderr)
        print(f"Confianza promedio: {stats.get('avg_confidence', 0):.2f}", file=sys.stderr)
        print("Datos guardados en 'intel_subs.db'", file=sys.stderr)
        print("="*40 + "\n", file=sys.stderr)
