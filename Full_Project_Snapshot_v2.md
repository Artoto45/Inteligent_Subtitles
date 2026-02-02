# Snapshot del Proyecto - V2.0
Fecha: 2026-02-01
Descripción: Sistema completo de subtitulado en tiempo real con Launcher, Voicemeeter Automation y Smart Streaming.

## Estructura de Archivos
- launcher.py (GUI de Arranque)
- main.py (Orquestador)
- voicemeeter_controller.py (Control de Audio)
- dg_voicemeeter_stream.py (Streaming Deepgram)
- dashboard.py (Analytics)
- overlay_captions.py (Visualización)
- database.py (Persistencia)
- session_manager.py (Gestión de Sesiones)
- monitor.py (Vigilancia Visual)
- mock_vicidial.py (Simulador)
- config.json (Configuración)
- requirements.txt (Dependencias)

---

### [FILE] launcher.py
```python
import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
import subprocess
import sys

# Definición de Modos
MODES = {
    "Operación (Producción)": "operation",
    "Pruebas (Simulador)": "test",
    "Entrenamiento (Mock Audio)": "training",
    "Pruebas Unitarias": "unittest",
    "Pruebas Modulares": "modular"
}
REVERSE_MODES = {v: k for k, v in MODES.items()}

class LauncherApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Campaign Kings - Intelligent Subtitling Launcher")
        self.root.geometry("500x450")
        
        # Estilo Dark
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.configure_styles()
        self.root.configure(bg="#2E2E2E")

        self.config_data = self.load_config()
        
        self.create_widgets()

    def configure_styles(self):
        self.style.configure("TFrame", background="#2E2E2E")
        self.style.configure("TLabel", background="#2E2E2E", foreground="white", font=("Arial", 11))
        self.style.configure("TButton", font=("Arial", 12, "bold"), background="#4CAF50", foreground="white")
        self.style.configure("TCheckbutton", background="#2E2E2E", foreground="white", font=("Arial", 10))
        self.style.map("TButton", background=[("active", "#45a049")])
        self.style.configure("Header.TLabel", font=("Arial", 16, "bold"), foreground="#FFD700")

    def load_config(self):
        try:
            with open("config.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"mode": "operation", "voicemeeter": {"enabled": True}}

    def save_config(self):
        # Actualizar data local con valores de UI
        selected_label = self.mode_var.get()
        mode_key = MODES.get(selected_label, "operation")
        self.config_data["mode"] = mode_key
        
        # Voicemeeter settings
        if "voicemeeter" not in self.config_data:
            self.config_data["voicemeeter"] = {}
            
        self.config_data["voicemeeter"]["enabled"] = self.vm_enabled_var.get()
        self.config_data["voicemeeter"]["client_device_name_substr"] = self.vm_device_var.get()

        try:
            with open("config.json", "w", encoding="utf-8") as f:
                json.dump(self.config_data, f, indent=4)
            return True
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo guardar config.json: {e}")
            return False

    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Header
        ttk.Label(main_frame, text="🚀 Configuración de Arranque", style="Header.TLabel").pack(pady=(0, 20))

        # 1. Selector de MODO
        mode_frame = ttk.LabelFrame(main_frame, text="Modo de Ejecución", padding="10")
        mode_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(mode_frame, text="Selecciona el entorno:").pack(anchor=tk.W)
        
        current_mode = self.config_data.get("mode", "operation")
        default_label = REVERSE_MODES.get(current_mode, "Operación (Producción)")
        
        self.mode_var = tk.StringVar(value=default_label)
        mode_combo = ttk.Combobox(mode_frame, textvariable=self.mode_var, values=list(MODES.keys()), state="readonly", font=("Arial", 10))
        mode_combo.pack(fill=tk.X, pady=5)
        
        # Descripción dinámica
        self.desc_label = ttk.Label(mode_frame, text="Carga base de datos real y conecta servicios.", font=("Arial", 9, "italic"), foreground="#AAAAAA")
        self.desc_label.pack(anchor=tk.W)
        mode_combo.bind("<<ComboboxSelected>>", self.update_description)
        self.update_description(None) # Init

        # 2. Configuración de Audio (Voicemeeter)
        vm_frame = ttk.LabelFrame(main_frame, text="Audio Automation (Voicemeeter)", padding="10")
        vm_frame.pack(fill=tk.X, pady=10)
        
        vm_config = self.config_data.get("voicemeeter", {})
        self.vm_enabled_var = tk.BooleanVar(value=vm_config.get("enabled", True))
        
        cb_vm = ttk.Checkbutton(vm_frame, text="Habilitar Control Automático Voicemeeter", variable=self.vm_enabled_var, command=self.toggle_vm_options)
        cb_vm.pack(anchor=tk.W)
        
        # Opciones avanzadas de VM
        self.vm_options_frame = ttk.Frame(vm_frame)
        self.vm_options_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(self.vm_options_frame, text="Dispositivo Cliente (Output):").pack(anchor=tk.W)
        self.vm_device_var = tk.StringVar(value=vm_config.get("client_device_name_substr", "Voicemeeter Out B1"))
        ttk.Entry(self.vm_options_frame, textvariable=self.vm_device_var).pack(fill=tk.X)

        self.toggle_vm_options() # Init state

        # 3. Botón de Lanzamiento
        launch_btn = ttk.Button(main_frame, text="GUARDAR Y EJECUTAR", command=self.launch)
        launch_btn.pack(fill=tk.X, pady=(30, 0), ipady=10)
        
        ttk.Label(main_frame, text="v1.0 - Campaign Kings", font=("Arial", 8), foreground="#555").pack(side=tk.BOTTOM, pady=10)

    def toggle_vm_options(self):
        if self.vm_enabled_var.get():
            for child in self.vm_options_frame.winfo_children():
                try: child.configure(state='normal')
                except: pass
        else:
            for child in self.vm_options_frame.winfo_children():
                try: child.configure(state='disabled')
                except: pass

    def update_description(self, event):
        label = self.mode_var.get()
        mode = MODES.get(label)
        descriptions = {
            "operation": "🟢 PROD: Base de datos REAL, Deepgram activo, Monitor visual.",
            "test": "🟡 TEST: Base de datos dummy, Simulador de Vicidial.",
            "training": "🟣 TRAIN: Modo práctica con audios pre-grabados (WIP).",
            "unittest": "🔵 DEV: Ejecuta diagnósticos de sistema.",
            "modular": "🧪 DEV: Pruebas aisladas de componentes."
        }
        self.desc_label.config(text=descriptions.get(mode, ""))

    def launch(self):
        if self.save_config():
            self.root.destroy()
            print("[Launcher] Iniciando sistema principal...")
            # Ejecutar main.py en el mismo proceso para evitar que la IDE cierre la sesión
            try:
                import main
                main.main()
            except Exception as e:
                print(f"[Launcher] Error crítico lanzando main: {e}")
                input("Presiona ENTER para salir...")

if __name__ == "__main__":
    root = tk.Tk()
    app = LauncherApp(root)
    root.mainloop()
```

### [FILE] voicemeeter_controller.py
```python
# voicemeeter_controller.py
import sys
import time
import json

try:
    import voicemeeterlib  # provisto por "voicemeeter-api"
except Exception:
    voicemeeterlib = None


class VoicemeeterController:
    def __init__(self, config: dict):
        self.cfg = (config or {}).get("voicemeeter", {})
        self.enabled = bool(self.cfg.get("enabled", False))
        self.kind = self.cfg.get("kind", "banana")
        self.vm = None

        # Mapeos configurables
        strip_map = self.cfg.get("strip_map", {})
        bus_map = self.cfg.get("bus_map", {})
        self.mic_strip = int(strip_map.get("mic_strip", 0))
        self.vaio_strip = int(strip_map.get("vaio_strip", 3))
        self.b1_bus = int(bus_map.get("b1_bus", 0))

        defaults = self.cfg.get("defaults", {})
        self.mic_gain_db = float(defaults.get("mic_gain_db", 0.0))
        self.vaio_gain_db = float(defaults.get("vaio_gain_db", 0.0))
        self.mute_mic_when_idle = bool(defaults.get("mute_mic_when_idle", True))

    def available(self) -> bool:
        return self.enabled and sys.platform.startswith("win") and (voicemeeterlib is not None)

    def connect(self) -> bool:
        """Conecta a Voicemeeter (no crea audio routing por sí solo: sólo controla parámetros)."""
        if not self.available():
            return False

        try:
            # Context manager es lo más seguro, pero aquí mantenemos una sesión larga.
            self.vm = voicemeeterlib.api(self.kind)
            self.vm.login()
            return True
        except Exception as e:
            print(f"[Voicemeeter] No se pudo conectar: {e}", file=sys.stderr)
            self.vm = None
            return False

    def disconnect(self):
        try:
            if self.vm:
                self.vm.logout()
        except Exception:
            pass
        self.vm = None

    def apply_idle_patch(self):
        """Estado idle: baja volumen/mute para evitar ruido cuando no hay llamada."""
        if not self.vm:
            return
        try:
            if self.mute_mic_when_idle:
                self.vm.strip[self.mic_strip].mute = True
            # Puedes bajar gains si quieres:
            # self.vm.strip[self.vaio_strip].gain = -20.0
        except Exception as e:
            print(f"[Voicemeeter] Error apply_idle_patch: {e}", file=sys.stderr)

    def apply_call_patch(self):
        """Estado llamada: asegura ruteos y ganancias."""
        if not self.vm:
            return
        try:
            # Gains base
            self.vm.strip[self.mic_strip].gain = self.mic_gain_db
            self.vm.strip[self.vaio_strip].gain = self.vaio_gain_db

            # Unmute mic para la llamada
            self.vm.strip[self.mic_strip].mute = False

            # Ejemplo: asegurar que ambos strips salgan por B1 (según tu routing)
            # IMPORTANTE: En Voicemeeter, B1/B2/B3 suelen ser buses virtuales.
            # En voicemeeter-api se exponen como propiedades booleanas en el strip.
            self.vm.strip[self.mic_strip].B1 = True
            self.vm.strip[self.vaio_strip].B1 = True

        except Exception as e:
            print(f"[Voicemeeter] Error apply_call_patch: {e}", file=sys.stderr)

    def debug_print_labels(self):
        """Útil para descubrir qué strip es cuál en tu instalación."""
        if not self.vm:
            return
        try:
            for i in range(0, 8):
                try:
                    print(f"[Voicemeeter] strip[{i}] label={self.vm.strip[i].label}", file=sys.stderr)
                except Exception:
                    pass
        except Exception:
            pass
```

### [FILE] dg_voicemeeter_stream.py
```python
import asyncio
import websockets
import json
import sounddevice as sd
import sys
import os
from dotenv import load_dotenv
import monitor
from session_manager import SessionManager
from voicemeeter_controller import VoicemeeterController

def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

CONFIG = load_config()
vm_ctrl = VoicemeeterController(CONFIG)


# Cargar entorno
load_dotenv()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")
DEEPGRAM_URL = "wss://api.deepgram.com/v1/listen?model=nova-3&smart_format=true&language=es&encoding=linear16&sample_rate=16000"

# Estado Global
session = SessionManager()

class AudioStreamer:
    """Manages a single audio stream (mic or loopback) to Deepgram."""
    def __init__(self, device_name_substr, label, session_manager):
        self.device_name_substr = device_name_substr # Ej: "Voicemeeter", "Microphone"
        self.label = label # 'client' or 'agent'
        self.session_manager = session_manager
        self.device_index = None
        self.running = True
        self.channels = 1 # Default ideal
        self.max_channels = 1 # Capability real del device

    def find_device(self):
        """Busca el índice del dispositivo por nombre parcial."""
        print(f"[{self.label.upper()}] Buscando dispositivo '{self.device_name_substr}'...", file=sys.stderr)
        try:
            devices = sd.query_devices()
            for i, dev in enumerate(devices):
                if self.device_name_substr.lower() in dev['name'].lower() and dev['max_input_channels'] > 0:
                    print(f"[{self.label.upper()}] -> Encontrado: {dev['name']} (ID: {i})", file=sys.stderr)
                    self.device_index = i
                    self.max_channels = int(dev['max_input_channels']) # Guardar para fallback
                    # NO forzar self.channels aquí, probaremos 1 primero
                    return i
            print(f"[{self.label.upper()}] NO se encontró dispositivo.", file=sys.stderr)
            return None
        except Exception as e:
            print(f"Error listando dispositivos: {e}", file=sys.stderr)
            return None

    async def sender(self, ws):
        """Captura audio y lo envía por WS."""
        loop = asyncio.get_event_loop()
        input_queue = asyncio.Queue()

        def callback(indata, frames, time, status):
            if status:
                print(f"[{self.label}] Audio status: {status}", file=sys.stderr)
            loop.call_soon_threadsafe(input_queue.put_nowait, indata.copy().tobytes())

        # Auto-detectar capabilities (rate)
        try:
            dev_info = sd.query_devices(self.device_index, 'input')
            self.samplerate = int(dev_info['default_samplerate'])
            print(f"[{self.label.upper()}] Detected Rate: {self.samplerate}Hz. Max Channels: {self.max_channels}", file=sys.stderr)
        except Exception as e:
            print(f"[{self.label.upper()}] Error consultando dispositivo: {e}. Default 16000Hz.", file=sys.stderr)
            self.samplerate = 16000

        # Intentar configuración robusta (Mono -> Stereo -> Max)
        stream = None
        
        # Orden de preferencia: 1 -> 2 -> Max Nativo
        options = [1, 2, self.max_channels]
        # Eliminar duplicados y 0
        options = list(dict.fromkeys([x for x in options if x > 0]))

        for ch in options:
            try:
                print(f"[{self.label.upper()}] Intentando abrir stream: {self.samplerate}Hz, {ch}ch", file=sys.stderr)
                stream = sd.InputStream(
                    device=self.device_index,
                    channels=ch,
                    samplerate=self.samplerate,
                    callback=callback,
                    blocksize=4096,
                    dtype='int16'
                )
                stream.start() # Probar si arranca
                self.channels = ch # Confirmar canales exitosos
                print(f"[{self.label.upper()}] Stream abierto con éxito ({ch}ch).", file=sys.stderr)
                break
            except Exception as e:
                print(f"[{self.label.upper()}] Falló intento {ch}ch: {e}", file=sys.stderr)
                if stream: 
                    stream.close()
                stream = None
                await asyncio.sleep(0.5)

        if stream is None:
             print(f"[{self.label.upper()}] FATAL: No se pudo abrir ninguna configuración de audio.", file=sys.stderr)
             self.running = False
             return

        # KeepAlive Task: Evita timeouts (Error 1011) enviando silencio si no hay audio
        async def keep_alive():
            while self.running:
                await asyncio.sleep(3)
                # Enviar un frame de silencio
                try:
                    # 1024 muestras * 2 bytes (int16) * canales
                    silence = b'\x00' * 2048 * self.channels 
                    await ws.send(silence)
                except:
                    break

        keep_alive_task = asyncio.create_task(keep_alive())

        try:
            with stream:
                while self.running:
                    data = await input_queue.get()
                    await ws.send(data)
        except Exception as e:
            print(f"[{self.label.upper()}] Error en stream sender: {e}", file=sys.stderr)
        finally:
            keep_alive_task.cancel()
            if stream:
                print(f"[{self.label.upper()}] Cerrando stream de audio...", file=sys.stderr)
                stream.close()

    async def receiver(self, ws):
        """Recibe transcripciones y las guarda."""
        async for message in ws:
            if not self.running: break
            try:
                data = json.loads(message)
                
                # Check for Metadata messages or other types
                if 'channel' in data:
                    channel_data = data['channel']
                    # Verify channel_data is dict (sometimes could be list in weird edge cases?)
                    if isinstance(channel_data, dict):
                         alternatives = channel_data.get('alternatives', [])
                         if alternatives:
                            transcript = alternatives[0]['transcript']
                            confidence = alternatives[0]['confidence']
                            if transcript.strip():
                                # Imprimir en consola con etiqueta
                                prefix = ">>>" if self.label == "client" else "###"
                                print(f"{prefix} [{self.label.upper()}] {transcript}", file=sys.stdout, flush=True)
                                
                                # Guardar en DB con el speaker correcto
                                self.session_manager.save_transcription(
                                    transcript, 
                                    confidence=confidence, 
                                    speaker=self.label
                                )
                    else:
                         pass # Ignorar si channel no es dict
            except Exception as e:
                # Debug de estructura JSON si falla
                print(f"[{self.label}] Error parsing JSON: {e}", file=sys.stderr)

    async def run(self):
        """Bucle de conexión Inteligente (Solo conecta si hay llamada activa)."""
        extra_headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}
        
        while self.running:
            # 1. Espera Pasiva: ¿Hay llamada activa?
            # Consultamos session_manager directamente (que es actualizado por el monitor visual)
            if not self.session_manager.is_active():
                await asyncio.sleep(0.5)
                continue
                
            # 2. Llamada Detectada -> Iniciar Streaming
            # Encontrar dispositivo si no tenemos uno (o re-validar)
            if self.device_index is None:
                if self.find_device() is None:
                    print(f"[{self.label.upper()}] Esperando dispositivo audio...", file=sys.stderr)
                    await asyncio.sleep(2)
                    continue

            try:
                # Determinar Sample Rate
                try:
                    info = sd.query_devices(self.device_index, 'input')
                    rate = int(info['default_samplerate'])
                except:
                    rate = 16000
                
                # Construir URL dinámica
                current_id = self.session_manager.current_session_id or "unknown"
                url = f"wss://api.deepgram.com/v1/listen?model=nova-3&language=es&encoding=linear16&sample_rate={rate}&channels={self.channels}&smart_format=true&interim_results=true&utterance_end_ms=1000&vad_events=true&tag={current_id}"
                
                print(f"[{self.label.upper()}] 📞 Llamada Activa -> Conectando a Deepgram...", file=sys.stderr)
                
                async with websockets.connect(url, additional_headers=extra_headers) as ws:
                    print(f"[{self.label.upper()}] 🟢 En vivo.", file=sys.stderr)
                    
                    # Lanzar tareas de envío/recepción
                    # Estas tareas DEBEN detenerse si la sesión deja de estar activa
                    sender_task = asyncio.create_task(self.sender(ws))
                    receiver_task = asyncio.create_task(self.receiver(ws))
                    
                    # Loop de vigilancia de estado mientras estamos conectados
                    while self.running and self.session_manager.is_active():
                        await asyncio.sleep(0.5)
                        # Verificar si las tareas siguen vivas (por si hubo error interno)
                        if sender_task.done() or receiver_task.done():
                            break
                    
                    # 3. Fin de Llamada o Error -> Limpieza
                    print(f"[{self.label.upper()}] ⏸️ Fin de llamada (o error) -> Desconectando...", file=sys.stderr)
                    
                    # Cancelar tareas si siguen corriendo
                    if not sender_task.done(): sender_task.cancel()
                    if not receiver_task.done(): receiver_task.cancel()
                    
                    # Esperar limpieza
                    await asyncio.gather(sender_task, receiver_task, return_exceptions=True)

            except Exception as e:
                print(f"[{self.label.upper()}] Error de Conexión: {e}", file=sys.stderr)
                await asyncio.sleep(2) # Backoff de error


async def main_loop():
    """Bucle principal: Lanza Monitor + 2 Audio Streams."""
    
    # 0) Conectar Voicemeeter (si aplica)
    if vm_ctrl.available():
        if vm_ctrl.connect():
            vm_ctrl.apply_idle_patch()
            vm_ctrl.debug_print_labels()

    # 1. Iniciar Monitor (Visual)
    # Lo lanzamos como tarea independiente
    monitor_task = asyncio.create_task(monitor.monitor_loop(session, interval=1.5))
    
    # 2. Configurar Streams de Audio
    # Leer substrings desde config
    vm_cfg = CONFIG.get("voicemeeter", {})
    client_dev = vm_cfg.get("client_device_name_substr", "Voicemeeter Out B1")
    agent_dev = vm_cfg.get("agent_device_name_substr", "Microphone")

    # Cliente: Usa Voicemeeter (Audio del sistema/Llamada)
    client_stream = AudioStreamer(client_dev, "client", session)
    
    # Agente: Usa Micrófono (Audio local)
    agent_stream = AudioStreamer(agent_dev, "agent", session) 
    
    # 3. Tarea adicional: “watcher” de estado de llamada para aplicar patches
    async def voicemeeter_patch_watcher():
        last_state = False
        while True:
            state = session.is_active()
            if state != last_state:
                if state:
                    print("[Voicemeeter] Session activa -> apply_call_patch()", file=sys.stderr)
                    vm_ctrl.apply_call_patch()
                else:
                    print("[Voicemeeter] Session inactiva -> apply_idle_patch()", file=sys.stderr)
                    vm_ctrl.apply_idle_patch()
                last_state = state
            await asyncio.sleep(0.25)

    patch_task = asyncio.create_task(voicemeeter_patch_watcher())
    
    # 4. Correr todo en paralelo
    try:
        await asyncio.gather(
            client_stream.run(),
            agent_stream.run(),
            monitor_task,
            patch_task
        )
    finally:
        if vm_ctrl.available():
            vm_ctrl.disconnect()


if __name__ == '__main__':
    # Configurar Loop
    # Windows fix para subprocess/asyncio
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        pass
```

### [FILE] main.py
```python
import subprocess
import sys
import time
import os
import signal
import json # Added
import database # Added
import auto_installer

def main():
    # 1. Verificar dependencias
    print("[Main] Verificando dependencias...")
    auto_installer.ensure_dependencies()

    # Rutas de los scripts
    base_dir = os.path.dirname(os.path.abspath(__file__))
    stream_script = os.path.join(base_dir, "dg_voicemeeter_stream.py")
    dashboard_script = os.path.join(base_dir, "dashboard.py")
    overlay_script = os.path.join(base_dir, "overlay_captions.py")
    mock_vicidial_script = os.path.join(base_dir, "mock_vicidial.py")

    print("[Main] Iniciando aplicación...")
    print("[Main] Presiona Ctrl+C en esta ventana para cerrar todo.")

    # 2. Iniciar procesos
    dashboard_process = None
    audio_process = None
    overlay_process = None
    mock_process = None

    try:
        # Cargar Configuración
        with open("config.json", "r") as f:
            config = json.load(f)
            mode = config.get("mode", "operation")

        # Configurar DB Environment
        database.set_db_mode(mode)

        print(f"[Main] Modo detectado: {mode.upper()}")

        # A) Dashboard (Analítica)
        print("[Main] Lanzando Dashboard...", file=sys.stderr)
        dashboard_process = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", dashboard_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE
        )

        # B) Mock Vicidial (Solo en Test Mode)
        if mode == "test":
            print("[Main] Lanzando Simulador Vicidial (TEST MODE)...", file=sys.stderr)
            mock_cmd = [sys.executable, mock_vicidial_script]
            mock_process = subprocess.Popen(mock_cmd, cwd=base_dir) 
            time.sleep(2) 

        # C) Audio (Backend)
        audio_process = subprocess.Popen(
            [sys.executable, stream_script],
            stdout=subprocess.PIPE,
            stderr=sys.stderr, 
            bufsize=0 
        )

        # D) Overlay (Frontend)
        overlay_process = subprocess.Popen(
            [sys.executable, overlay_script],
            stdin=audio_process.stdout,
            stdout=sys.stdout,
            stderr=sys.stderr
        )

        audio_process.stdout.close()
        overlay_process.wait()

    except KeyboardInterrupt:
        print("\n[Main] Interrupción de usuario detectada.")
    except Exception as e:
        print(f"[Main] Error inesperado: {e}")
    finally:
        print("[Main] Cerrando procesos...")
        
        # Matar procesos si siguen vivos
        if overlay_process is not None and overlay_process.poll() is None:
            overlay_process.terminate()
        
        if audio_process is not None and audio_process.poll() is None:
            audio_process.terminate()

        if dashboard_process is not None and dashboard_process.poll() is None:
            dashboard_process.terminate()
            
        if mock_process is not None and mock_process.poll() is None:
            mock_process.terminate()
            
        print("[Main] Todo cerrado. Hasta luego.")

if __name__ == "__main__":
    main()
```

### [FILE] overlay_captions.py
```python
import sys
import tkinter as tk
from threading import Thread
import queue
import json
import time

def load_config():
    try:
        with open("config.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

CONFIG = load_config()
CLEANUP_MS = CONFIG.get("subtitle_cleanup_delay_ms", 5000)

# Estilos
FONT_STYLE = ("Arial", 16, "bold")
BG_COLOR = "black"
TEXT_COLOR = "#FFFF00" # Amarillo para mejor contraste, o blanco puro
INITIAL_ALPHA = 0.8

class SubtitleOverlay:
    def __init__(self, root):
        self.root = root
        self.last_update_time = time.time()
        
        self.setup_window()
        self.create_widgets()
        
        # Cola de mensajes
        self.msg_queue = queue.Queue()
        self.running = True
        
        # Thread de escucha
        self.listener_thread = Thread(target=self.read_stdin, daemon=True)
        self.listener_thread.start()
        
        # Loop de GUI
        self.check_queue()
        self.cleanup_check()

    def setup_window(self):
        self.root.overrideredirect(True)
        self.root.wm_attributes("-topmost", True)
        self.root.wm_attributes("-alpha", INITIAL_ALPHA)
        self.root.configure(bg=BG_COLOR)
        
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        width = 1000
        height = 150
        x = (screen_width // 2) - (width // 2)
        y = screen_height - 250
        self.root.geometry(f"{width}x{height}+{x}+{y}")
        
        # Drag & Drop
        self.root.bind("<Button-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)

    def create_widgets(self):
        self.label = tk.Label(
            self.root, 
            text="... Esperando audio ...", 
            font=FONT_STYLE, 
            fg=TEXT_COLOR, 
            bg=BG_COLOR,
            wraplength=950,
            justify="center"
        )
        self.label.pack(expand=True, fill='both', padx=20, pady=20)
        
        # Botón cerrar
        close_btn = tk.Button(
            self.root, 
            text="✕", 
            command=self.close_app, 
            bg="#333", 
            fg="white", 
            bd=0,
            activebackground="#555",
            activeforeground="white",
            font=("Arial", 10)
        )
        close_btn.place(x=970, y=5, width=25, height=25)

    def start_move(self, event):
        self.x = event.x
        self.y = event.y

    def do_move(self, event):
        deltax = event.x - self.x
        deltay = event.y - self.y
        x = self.root.winfo_x() + deltax
        y = self.root.winfo_y() + deltay
        self.root.geometry(f"+{x}+{y}")

    def read_stdin(self):
        """Lee de stdin hasta EOF."""
        try:
            for line in sys.stdin:
                if not self.running: break
                text = line.strip()
                if text:
                    self.msg_queue.put(text)
        except Exception:
            pass
        finally:
            # Si el stdin se cierra (backend muere), cerramos la app
            if self.running:
                self.msg_queue.put("__CLOSE__")

    def check_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg == "__CLOSE__":
                    self.close_app()
                    return
                
                self.label.config(text=msg)
                self.last_update_time = time.time()
        except queue.Empty:
            pass
        
        if self.running:
            self.root.after(50, self.check_queue)

    def cleanup_check(self):
        """Borra el texto si pasó mucho tiempo."""
        if time.time() - self.last_update_time > (CLEANUP_MS / 1000.0):
            current_text = self.label.cget("text")
            if current_text != "":
                 self.label.config(text="")
        
        if self.running:
            self.root.after(1000, self.cleanup_check)

    def close_app(self):
        self.running = False
        self.root.destroy()
        sys.exit(0)

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = SubtitleOverlay(root)
        root.mainloop()
    except Exception as e:
        print(f"[Overlay] CRASH: {e}", file=sys.stderr)
        with open("overlay_crash.log", "w") as f:
            f.write(str(e))
```

### [FILE] config.json
```json
{
    "deepgram_api_key": "DEEPGRAM_API_KEY",
    "vicidial_url": "https://vicidial.example.com",
    "monitor_region": [
        0,
        0,
        1920,
        1080
    ],
    "mode": "test",
    "voicemeeter": {
        "enabled": false,
        "kind": "banana",
        "patch_on_call_profile": "call",
        "patch_idle_profile": "idle",
        "client_device_name_substr": "Voicemeeter Out B1",
        "agent_device_name_substr": "Microphone",
        "strip_map": {
            "mic_strip": 0,
            "vaio_strip": 3
        },
        "bus_map": {
            "b1_bus": 0
        },
        "defaults": {
            "mic_gain_db": 0.0,
            "vaio_gain_db": 0.0,
            "mute_mic_when_idle": true
        }
    }
}
```

### [FILE] auto_installer.py
```python
import subprocess
import sys
import importlib

# Lista de dependencias requeridas basada en el documento [cite: 86, 92-95]
REQUIRED = [
    ('websockets', 'websockets'),
    ('sounddevice', 'sounddevice'),
    ('numpy', 'numpy'),
    ('dotenv', 'python-dotenv'),
    ('uiautomation', 'uiautomation'),
    ('voicemeeterlib', 'voicemeeter-api'),
    ('win32com', 'pywin32'),
    # Tkinter es nativo de Python
]

def ensure_dependencies():
    """Verifica e instala dependencias automáticamente."""
    print("Verificando dependencias del sistema...")
    for import_name, pip_name in REQUIRED:
        try:
            importlib.import_module(import_name)
        except ImportError:
            print(f"Instalando {pip_name}...")
            try:
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', pip_name])
                print(f"{pip_name} instalado correctamente.")
            except subprocess.CalledProcessError as e:
                print(f"Error crítico instalando {pip_name}: {e}")
                sys.exit(1)

if __name__ == '__main__':
    ensure_dependencies()
```
