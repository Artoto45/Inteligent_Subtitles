# Project Snapshot: Intelligent Subtitling System
**Generated:** 2026-02-01
**Description:** Full source code dump for architecture analysis.

## File Map
1.  `main.py`: Entry point and process manager.
2.  `dashboard.py`: Streamlit analytics interface.
3.  `dg_voicemeeter_stream.py`: Multi-stream audio handler (Deepgram).
4.  `database.py`: SQLite persistence layer.
5.  `business_logic.py`: Cost and payroll calculations.
6.  `session_manager.py`: Context and session lifecycle.
7.  `monitor.py`: Background visual scanner.
8.  `visual_extractor.py`: UI Automation logic.
9.  `overlay_captions.py`: Tkinter-based visual subtitles.
10. `mock_vicidial.py`: Test simulator.
11. `config.json`: Configuration.
12. `requirements.txt`: Dependencies.

---

## Source Code

### 1. main.py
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

### 2. dashboard.py
```python
import streamlit as st
import sqlite3
import database
import pandas as pd
import datetime
import time
from business_logic import PayrollCalculator

# Configuración
st.set_page_config(
    page_title="Intelligent Subtitling Dashboard",
    page_icon="📊",
    layout="wide"
)

# Cargar Modo y DB
import json
try:
    with open("config.json", "r") as f:
        config = json.load(f)
        MODE = config.get("mode", "operation")
except:
    MODE = "operation"

database.set_db_mode(MODE)
database.init_db() # Asegurar que la DB (test o prod) exista

# Inicializar Calculadora
payroll = PayrollCalculator()

# --- ESTILOS CSS ---
st.markdown("""
<style>
    .reportview-container {
        background: #0e1117;
    }
    .metric-card {
        background-color: #262730;
        padding: 15px;
        border-radius: 10px;
        color: white;
    }
    .stDataFrame {
        border: 1px solid #444;
    }
</style>
""", unsafe_allow_html=True)

# --- BASE DE DATOS ---
DB_FILE = "intel_subs.db"

def get_connection():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def load_sessions():
    conn = get_connection()
    try:
        query = """
        SELECT 
            session_id, 
            start_time, 
            end_time, 
            avg_confidence,
            outcome,
            (SELECT COUNT(*) FROM transcripts t WHERE t.session_id = s.session_id) as phrases,
            (SELECT COUNT(DISTINCT phase) FROM transcripts t WHERE t.session_id = s.session_id) as unique_phases
        FROM sessions s
        ORDER BY start_time DESC
        """
        df = pd.read_sql_query(query, conn)
        return df
    finally:
        conn.close()

def get_global_confidence():
    conn = get_connection()
    try:
        # Calculate true average from all individual phrases
        query = "SELECT AVG(confidence) FROM transcripts"
        result = conn.execute(query).fetchone()[0]
        return result if result else 0.0
    finally:
        conn.close()

def load_transcripts(session_id):
    conn = get_connection()
    try:
        query = """
        SELECT timestamp, text, confidence, phase, duration_ms 
        FROM transcripts 
        WHERE session_id = ?
        ORDER BY timestamp ASC
        """
        df = pd.read_sql_query(query, conn, params=(session_id,))
        return df
    finally:
        conn.close()

# --- SIDEBAR ---
st.sidebar.title("🔍 Filtros & Control")
auto_refresh = st.sidebar.checkbox("Auto-Refresh (Live)", value=False)
if auto_refresh:
    time.sleep(2)
    st.rerun()

if MODE == "test":
    st.sidebar.warning("🛠️ MODO PRUEBA ACTIVO")
    st.sidebar.info("Los datos se guardan en una base de datos de test separada.")

st.sidebar.markdown("---")
st.sidebar.header("💰 Nómina al Instante")
# Simulación de Clock-In (Primer log del día)
shift_start = st.sidebar.time_input("Hora Inicio Jornada", value=database.get_first_activity_today() or datetime.time(10, 0))

# --- MAIN ---
st.title("📊 Intelligent Subtitling Analytics")
st.markdown("### Visión General de Llamadas y 'Process Intuition'")

# 1. KPIs Globales
sessions_df = load_sessions()

if not sessions_df.empty:
    sessions_df['start_time'] = pd.to_datetime(sessions_df['start_time'])
    
    # KPIs
    total_calls = len(sessions_df)
    total_phrases = sessions_df['phrases'].sum()
    
    # Precise Global Confidence
    avg_conf = get_global_confidence()
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Llamadas", total_calls)
    with col2:
        st.metric("Total Frases Transcritas", total_phrases)
    with col3:
        st.metric("Calidad IA Promedio", f"{avg_conf*100:.1f}%")
    with col4:
        if not sessions_df.empty and 'start_time' in sessions_df.columns:
             last_call = sessions_df.iloc[0]['start_time'].strftime("%H:%M")
        else:
             last_call = "N/A"
        st.metric("Última Actividad", last_call)

    # --- SECCIÓN DE NOMINA / GAMIFICACIÓN ---
    st.markdown("---")
    st.subheader("🤑 Tu Dinero hoy")
    
    # Calcular Métricas de Negocio
    # Obtener KPI
    transfers_en = sessions_df[sessions_df['outcome'] == 'transfer_en'].shape[0] if not sessions_df.empty and 'outcome' in sessions_df.columns else 0
    transfers_es = sessions_df[sessions_df['outcome'] == 'transfer_es'].shape[0] if not sessions_df.empty and 'outcome' in sessions_df.columns else 0
    sales = sessions_df[sessions_df['outcome'] == 'sale'].shape[0] if not sessions_df.empty and 'outcome' in sessions_df.columns else 0
        
    start_dt = datetime.datetime.combine(datetime.date.today(), shift_start)
    hours_worked = payroll.calculate_shift_hours(start_dt)
    
    # Calcular Costos Reales (Duración Sesiones)
    usage_minutes = database.get_total_session_duration_today()
    
    earnings = payroll.calculate_daily_earnings(hours_worked, transfers_en, transfers_es, sales, usage_minutes)
    
    # Columnas de Progreso
    p_col1, p_col2, p_col3, p_col4 = st.columns(4)
    
    with p_col1:
        st.metric("Beneficio Neto", f"${earnings['total']:.2f}", delta=f"-${earnings['costs']:.2f} opertativo", delta_color="inverse")
        st.caption(f"Bruto: ${earnings['gross_total']:.2f}")
        
    with p_col2:
        st.metric("Pago Hrs/Costos", f"${earnings['base']:.2f}")
        st.caption(f"DG Cost: ${earnings['costs']:.2f}")

    with p_col3:
        # Barra de Progreso: Transferencias EN (Meta 20)
        progress = min(1.0, transfers_en / 20)
        st.write(f"**Meta Transf. (EN):** {transfers_en}/20")
        st.progress(progress)
        if earnings['locked_transfer_bonus']:
            st.caption(f"🔒 Faltan {20 - transfers_en}")
        else:
            st.success("🔓 Desbloqueado")

    with p_col4:
        # Barra de Progreso: Ventas (Meta 15 transf)
        st.write(f"**Ventas:** {sales}")
        st.write(f"Comisión: ${sales * payroll.SALE_COMMISSION:.2f}")
        if earnings['locked_sale_bonus']:
            st.caption("🔒 Req. 15 Transf.")

    # 2. Tabla de Sesiones Recientes
    st.markdown("---")
    st.subheader("📞 Historial de Sesiones")
    
    # Selector de Sesión
    session_map = {f"{row['session_id']} ({row['start_time'].strftime('%H:%M')})": row['session_id'] for index, row in sessions_df.iterrows()}
    
    selected_option = st.selectbox("Selecciona una sesión para ver detalles:", list(session_map.keys()))
    
    if selected_option:
        # Recuperar ID real del mapa
        selected_id = session_map[selected_option]
        
        # --- TAGGER UI (Etiquetado Manual) ---
        c1, c2 = st.columns([3, 1])
        with c1:
             st.markdown(f"## Detalle Sesión: `{selected_id}`")
        with c2:
            st.write("**Resultado:**")
            current_outcome = sessions_df[sessions_df['session_id'] == selected_id]['outcome'].values[0]
            current_index = 0
            options = ['none', 'transfer_en', 'transfer_es', 'sale']
            if current_outcome in options:
                current_index = options.index(current_outcome)
                
            new_outcome = st.selectbox("Tag", options, index=current_index, key=selected_id, label_visibility="collapsed")
            
            if new_outcome != current_outcome:
                database.update_session_outcome(selected_id, new_outcome)
                st.toast(f"Guardado: {new_outcome}")
                time.sleep(1)
                st.rerun()
        
        transcripts_df = load_transcripts(selected_id)
        
        if not transcripts_df.empty:
            # Layout Detalle
            d_col1, d_col2 = st.columns([2, 1])
            
            with d_col1:
                st.markdown("#### 📝 Transcripción Completa")
                
                for index, row in transcripts_df.iterrows():
                    # Color coding por fase
                    color = "#ffffff"
                    phase = row['phase']
                    if phase == 'INTRO': color = "#a8d5e2" # Azul claro
                    elif phase == 'NEGOCIACION': color = "#f9a825" # Naranja
                    elif phase == 'CIERRE': color = "#66bb6a" # Verde
                    elif phase == 'PROFUNDIZACION': color = "#dce775" # Lima
                    
                    st.markdown(
                        f"""
                        <div style='padding:5px; border-left: 4px solid {color}; margin-bottom: 5px;'>
                            <small style='color: #888;'>{row['timestamp']} | <b style='color:{color}'>{phase}</b> | Conf: {row['confidence']:.2f}</small><br>
                            {row['text']}
                        </div>
                        """, 
                        unsafe_allow_html=True
                    )

            with d_col2:
                st.markdown("#### 🧠 Intuición de Proceso")
                
                # Gráfico de Fases (Pie Chart)
                if 'phase' in transcripts_df.columns:
                    phase_counts = transcripts_df['phase'].value_counts()
                    st.bar_chart(phase_counts)
                
                st.markdown("#### Estadísticas de esta llamada")
                st.write(transcripts_df.describe()[['confidence', 'duration_ms']])
        else:
            st.info("Esta sesión no tiene transcripciones guardadas.")

else:
    st.warning("No hay datos encontrados en la base de datos.")

# Footer
st.markdown("---")
st.markdown("System Status: **Active** | Database: `Connected` | Visual Extractor: `Ready`")
```

### 3. dg_voicemeeter_stream.py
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

# Cargar entorno
load_dotenv()
DEEPGRAM_API_KEY = os.getenv("DEEPGRAM_API_KEY")

# Estado Global
session = SessionManager()

class AudioStreamer:
    """Manages a single audio stream (mic or loopback) to Deepgram."""
    def __init__(self, device_name_substr, label, session_manager):
        self.device_name_substr = device_name_substr 
        self.label = label 
        self.session_manager = session_manager
        self.device_index = None
        self.running = True
        self.channels = 1 
        self.max_channels = 1 

    def find_device(self):
        """Busca el índice del dispositivo por nombre parcial."""
        print(f"[{self.label.upper()}] Buscando dispositivo '{self.device_name_substr}'...", file=sys.stderr)
        try:
            devices = sd.query_devices()
            for i, dev in enumerate(devices):
                if self.device_name_substr.lower() in dev['name'].lower() and dev['max_input_channels'] > 0:
                    print(f"[{self.label.upper()}] -> Encontrado: {dev['name']} (ID: {i})", file=sys.stderr)
                    self.device_index = i
                    self.max_channels = int(dev['max_input_channels']) 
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
        options = [1, 2, self.max_channels]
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
                self.channels = ch 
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

        # KeepAlive Task
        async def keep_alive():
            while self.running:
                await asyncio.sleep(3)
                try:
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
                if 'channel' in data:
                    channel_data = data['channel']
                    if isinstance(channel_data, dict):
                         alternatives = channel_data.get('alternatives', [])
                         if alternatives:
                            transcript = alternatives[0]['transcript']
                            confidence = alternatives[0]['confidence']
                            if transcript.strip():
                                prefix = ">>>" if self.label == "client" else "###"
                                print(f"{prefix} [{self.label.upper()}] {transcript}", file=sys.stdout, flush=True)
                                
                                self.session_manager.save_transcription(
                                    transcript, 
                                    confidence=confidence, 
                                    speaker=self.label
                                )
            except Exception as e:
                print(f"[{self.label}] Error parsing JSON: {e}", file=sys.stderr)

    async def run(self):
        """Bucle de conexión Inteligente (Solo conecta si hay llamada activa)."""
        extra_headers = {"Authorization": f"Token {DEEPGRAM_API_KEY}"}
        
        while self.running:
            # 1. Espera Pasiva: ¿Hay llamada activa?
            if not self.session_manager.is_active():
                await asyncio.sleep(0.5)
                continue
                
            # 2. Llamada Detectada -> Iniciar Streaming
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
                    
                    sender_task = asyncio.create_task(self.sender(ws))
                    receiver_task = asyncio.create_task(self.receiver(ws))
                    
                    # Loop de vigilancia de estado mientras estamos conectados
                    while self.running and self.session_manager.is_active():
                        await asyncio.sleep(0.5)
                        if sender_task.done() or receiver_task.done():
                            break
                    
                    # 3. Fin de Llamada o Error -> Limpieza
                    print(f"[{self.label.upper()}] ⏸️ Fin de llamada (o error) -> Desconectando...", file=sys.stderr)
                    
                    if not sender_task.done(): sender_task.cancel()
                    if not receiver_task.done(): receiver_task.cancel()
                    
                    await asyncio.gather(sender_task, receiver_task, return_exceptions=True)

            except Exception as e:
                print(f"[{self.label.upper()}] Error de Conexión: {e}", file=sys.stderr)
                await asyncio.sleep(2) 


async def main_loop():
    """Bucle principal: Lanza Monitor + 2 Audio Streams."""
    
    # 1. Iniciar Monitor (Visual)
    monitor_task = asyncio.create_task(monitor.monitor_loop(session, interval=1.5))
    
    # 2. Configurar Streams de Audio
    client_stream = AudioStreamer("Voicemeeter Out B1", "client", session)
    agent_stream = AudioStreamer("Microphone", "agent", session) 
    
    # 3. Correr todo en paralelo
    await asyncio.gather(
        client_stream.run(),
        agent_stream.run(),
        monitor_task
    )


if __name__ == '__main__':
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        pass
```

### 4. database.py
```python
import sqlite3
import datetime
import os
import sys
import json

# Configuración
DB_FILE = "intel_subs.db" # Default Operation

def set_db_mode(mode):
    """Cambia el archivo de DB según el modo (test/operation)."""
    global DB_FILE
    if mode == "test":
        DB_FILE = "intel_subs_test.db"
    else:
        DB_FILE = "intel_subs.db"
    print(f"[DB] Modo: {mode.upper()} -> {DB_FILE}", file=sys.stderr)

def get_connection():
    """Establece conexión con la base de datos."""
    return sqlite3.connect(DB_FILE, timeout=30.0, check_same_thread=False)

def init_db():
    """Inicializa la estructura de tablas si no existen."""
    try:
        conn = get_connection()
        conn.execute("PRAGMA journal_mode=WAL;")
        c = conn.cursor()
        
        # Tabla de Sesiones
        c.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                end_time DATETIME,
                avg_confidence REAL,
                total_kewords INTEGER DEFAULT 0,
                outcome TEXT
            )
        ''')
        
        # Tabla de Transcripciones
        c.execute('''
            CREATE TABLE IF NOT EXISTS transcripts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                text TEXT,
                confidence REAL,
                duration_ms INTEGER,
                phase TEXT,
                speaker TEXT DEFAULT 'client',
                FOREIGN KEY(session_id) REFERENCES sessions(session_id)
            )
        ''')
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error inicializando base de datos: {e}", file=sys.stderr)

def update_session_outcome(session_id, outcome):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("UPDATE sessions SET outcome = ? WHERE session_id = ?", (outcome, session_id))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error actualizando outcome: {e}", file=sys.stderr)

def get_first_activity_today():
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT MIN(start_time) FROM sessions WHERE date(start_time, 'localtime') = date('now', 'localtime')")
        result = c.fetchone()[0]
        conn.close()
        
        if result:
            dt_utc = datetime.datetime.strptime(result, "%Y-%m-%d %H:%M:%S")
            now = datetime.datetime.now()
            utcnow = datetime.datetime.utcnow()
            offset = now - utcnow
            dt_local = dt_utc + offset
            return dt_local.time()
        return None
    except Exception as e:
        print(f"Error getting first activity: {e}", file=sys.stderr)
        return None

def get_total_session_duration_today():
    try:
        conn = get_connection()
        c = conn.cursor()
        query = """
            SELECT SUM((strftime('%s', end_time) - strftime('%s', start_time))) 
            FROM sessions 
            WHERE date(start_time, 'localtime') = date('now', 'localtime')
            AND end_time IS NOT NULL
        """
        c.execute(query)
        result = c.fetchone()[0]
        conn.close()
        if result:
            return float(result) / 60.0 # Segundos a Minutos
        return 0.0
    except Exception as e:
        return 0.0

def create_session(session_id):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO sessions (session_id) VALUES (?)", (session_id,))
        conn.commit()
        conn.close()
    except sqlite3.IntegrityError:
        pass
    except Exception as e:
        print(f"[DB] Error creando sesión: {e}", file=sys.stderr)

def end_session(session_id):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT AVG(confidence), COUNT(*) FROM transcripts WHERE session_id = ?", (session_id,))
        stats = c.fetchone()
        avg_conf = stats[0] if stats[0] else 0.0
        
        c.execute('''
            UPDATE sessions 
            SET end_time = CURRENT_TIMESTAMP,
                avg_confidence = ?
            WHERE session_id = ?
        ''', (avg_conf, session_id))
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error cerrando sesión: {e}", file=sys.stderr)

def insert_transcript(session_id, text, confidence, duration_ms=0, phase="Unknown", speaker="client"):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute('''
            INSERT INTO transcripts (session_id, text, confidence, duration_ms, phase, speaker)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (session_id, text, confidence, duration_ms, phase, speaker))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error guardando transcripción: {e}", file=sys.stderr)

def get_session_stats(session_id):
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("SELECT AVG(confidence), COUNT(*) FROM transcripts WHERE session_id = ?", (session_id,))
        avg_conf, count = c.fetchone()
        conn.close()
        return {
            "avg_confidence": avg_conf if avg_conf else 0.0,
            "total_phrases": count
        }
    except Exception:
        return {}
```

### 5. business_logic.py
```python
from datetime import datetime, time, timedelta

class PayrollCalculator:
    def __init__(self):
        # Tarifas
        self.HOURLY_RATE = 4.00
        self.TRANSFER_ES_RATE = 0.25
        self.TRANSFER_EN_RATE = 0.50
        self.SALE_COMMISSION = 5.00
        
        # Costos Operativos
        # Deepgram Nova-3 Ratio (Based on 31 Jan Report: $1.08 / 144min = $0.0075 Total)
        # Adjusted to 0.0040 per stream to match Total ~0.0080
        self.DEEPGRAM_RATE_PER_MIN = 0.0040 
        self.ACTIVE_STREAMS = 2 # Client + Agent
        
        # Reglas / Metas
        self.GOAL_TRANSFERS_EN_FOR_BONUS = 20 # Desbloquea comisiones por transferencia
        self.GOAL_TRANSFERS_EN_FOR_SALE = 15  # Desbloquea comisiones por venta
        
    def calculate_shift_hours(self, start_time: datetime, end_time: datetime = None):
        """Calcula horas pagas basado en horario (descontando Lunch)."""
        if not end_time:
            end_time = datetime.now()
            
        total_duration = (end_time - start_time).total_seconds() / 3600.0
        
        # Descuento de Lunch (1 hora) si la jornada cruza las 3-4 PM
        is_weekend = start_time.weekday() >= 5 
        paid_hours = total_duration
        if not is_weekend:
            if total_duration > 6.0:
                paid_hours -= 1.0
        return max(0.0, paid_hours)

    def calculate_daily_earnings(self, hours_worked, transfers_en, transfers_es, sales, actual_usage_minutes=0):
        # 1. Pago Base (Horas)
        base_pay = hours_worked * self.HOURLY_RATE
        
        # 2. Bonos (Condicionales)
        commission_pay = 0.0
        if transfers_en >= self.GOAL_TRANSFERS_EN_FOR_BONUS:
            commission_pay += (transfers_en * self.TRANSFER_EN_RATE)
            commission_pay += (transfers_es * self.TRANSFER_ES_RATE)
            
        if transfers_en >= self.GOAL_TRANSFERS_EN_FOR_SALE:
            commission_pay += (sales * self.SALE_COMMISSION)
            
        # 3. Costos (Deepgram)
        deepgram_cost = actual_usage_minutes * self.DEEPGRAM_RATE_PER_MIN * self.ACTIVE_STREAMS
        
        gross_total = base_pay + commission_pay
        net_total = gross_total - deepgram_cost
            
        return {
            "total": max(0.0, net_total),
            "gross_total": gross_total,
            "base": base_pay,
            "commissions": commission_pay,
            "costs": deepgram_cost,
            "locked_transfer_bonus": (transfers_en < self.GOAL_TRANSFERS_EN_FOR_BONUS),
            "locked_sale_bonus": (transfers_en < self.GOAL_TRANSFERS_EN_FOR_SALE)
        }
```

### 6. session_manager.py
```python
import uuid
import datetime
import database

class SessionManager:
    def __init__(self):
        self.current_session_id = None
        self.session_start_time = None
        self.phrase_count = 0
        database.init_db()

    def start_new_session(self, custom_id=None):
        if self.current_session_id:
            self.end_current_session()

        if custom_id:
            self.current_session_id = custom_id
        else:
            now = datetime.datetime.now()
            short_code = str(uuid.uuid4())[:4].upper()
            self.current_session_id = f"{now.strftime('%Y%m%d-%H%M')}-{short_code}"
        
        self.session_start_time = datetime.datetime.now()
        self.phrase_count = 0
        database.create_session(self.current_session_id)
        return self.current_session_id

    def end_current_session(self):
        if self.current_session_id:
            database.end_session(self.current_session_id)
            self.current_session_id = None
            self.session_start_time = None

    def is_active(self):
        """Devuelve True si hay una sesión activa."""
        return self.current_session_id is not None

    def determine_phase(self, text):
        if not self.session_start_time: return "Unknown"
        elapsed = (datetime.datetime.now() - self.session_start_time).seconds
        text_lower = text.lower()
        if elapsed < 45: return "INTRO"
        elif "precio" in text_lower or "costo" in text_lower: return "NEGOCIACION"
        elif "tarjeta" in text_lower or "acuerdo" in text_lower: return "CIERRE"
        elif elapsed > 600: return "PROFUNDIZACION"
        else: return "DESARROLLO"

    def save_transcription(self, text, confidence=1.0, speaker='client'):
        if self.current_session_id and text:
            phase = self.determine_phase(text)
            self.phrase_count += 1
            database.insert_transcript(
                self.current_session_id, 
                text, 
                confidence,
                phase=phase,
                speaker=speaker
            )

    def get_summary_stats(self):
        if self.current_session_id:
            return database.get_session_stats(self.current_session_id)
        return {}
```

### 7. monitor.py
```python
import asyncio
import visual_extractor
import sys
import comtypes

def safe_visual_scan():
    try:
        comtypes.CoInitialize()
        return visual_extractor.get_vicidial_context()
    except Exception as e:
        pass
    return None

async def monitor_loop(session_manager, interval=1.0):
    print("[Monitor] Iniciando vigilancia visual...", file=sys.stderr)
    last_detected_id = None
    
    while True:
        try:
            new_id = await asyncio.to_thread(safe_visual_scan)
            if new_id:
                if new_id != last_detected_id and new_id != session_manager.current_session_id:
                    print(f"\n[Monitor] ¡CAMBIO DETECTADO! -> {new_id}", file=sys.stderr)
                    session_manager.start_new_session(new_id)
                    last_detected_id = new_id
        except Exception as e:
            print(f"[Monitor] Error leve: {e}", file=sys.stderr)
        await asyncio.sleep(interval)
```

### 8. visual_extractor.py
```python
import uiautomation as auto
import time
import sys

def get_vicidial_context():
    window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Agent web client.*")
    if not window.Exists(0, 1):
        window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Vicidial.*")
    if not window.Exists(0, 1):
        return None

    auto.SetGlobalSearchTimeout(2.0) 

    try:
        def get_value_from_next_edit(label_control):
            if not label_control.Exists(0, 0.5): return ""
            curr = label_control.GetNextSiblingControl()
            for _ in range(5): 
                if not curr: break
                if curr.ControlType == auto.ControlType.EditControl:
                    return curr.GetValuePattern().Value
                curr = curr.GetNextSiblingControl()
            return ""

        status_el = window.TextControl(searchDepth=60, RegexName="(?i).*STATUS:.*")
        status_text = ""
        if status_el.Exists(0, 1):
            status_text = status_el.Name
        else:
            incoming_el = window.TextControl(searchDepth=60, RegexName="(?i).*Incoming.*")
            if incoming_el.Exists(0, 1):
                status_text = incoming_el.Name

        if status_text:
            import re
            phone_match = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', status_text)
            if phone_match: return f"Call-{phone_match.group(0)}"
            if "UID:" in status_text:
                parts = status_text.split("UID:")
                if len(parts) > 1: return f"UID-{parts[1].strip().split(' ')[0]}"
        
        phone_any = window.TextControl(searchDepth=60, RegexName=r".*\(\d{3}\).*")
        if phone_any.Exists(0, 1):
             raw = phone_any.Name
             import re
             match = re.search(r'\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}', raw)
             if match: return f"Call-{match.group(0)}"

        try:
            first_name = get_value_from_next_edit(window.TextControl(searchDepth=60, SubName="First Name"))
            last_name = get_value_from_next_edit(window.TextControl(searchDepth=60, SubName="Last Name"))
            if first_name or last_name: return f"Client-{first_name}_{last_name}".strip()
        except: pass

        phone_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Phone:"))
        vendor_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Vendor ID:"))
        email_val = get_value_from_next_edit(window.TextControl(searchDepth=20, SubName="Email:"))

        session_code = None
        if vendor_val: session_code = f"Lead-{vendor_val}"
        elif phone_val: session_code = f"Ph-{phone_val}"
        elif email_val: session_code = f"User-{email_val}"
        
        if session_code: return session_code
            
    except Exception as e:
        print(f"Error leyendo UI: {e}", file=sys.stderr)
    return None
```

### 9. overlay_captions.py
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
FONT_STYLE = ("Arial", 16, "bold")
BG_COLOR = "black"
TEXT_COLOR = "#FFFF00" 
INITIAL_ALPHA = 0.8

class SubtitleOverlay:
    def __init__(self, root):
        self.root = root
        self.last_update_time = time.time()
        self.setup_window()
        self.create_widgets()
        self.msg_queue = queue.Queue()
        self.running = True
        self.listener_thread = Thread(target=self.read_stdin, daemon=True)
        self.listener_thread.start()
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
        self.root.bind("<Button-1>", self.start_move)
        self.root.bind("<B1-Motion>", self.do_move)

    def create_widgets(self):
        self.label = tk.Label(self.root, text="... Esperando audio ...", font=FONT_STYLE, fg=TEXT_COLOR, bg=BG_COLOR, wraplength=950, justify="center")
        self.label.pack(expand=True, fill='both', padx=20, pady=20)
        close_btn = tk.Button(self.root, text="✕", command=self.close_app, bg="#333", fg="white", bd=0)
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
        try:
            for line in sys.stdin:
                if not self.running: break
                text = line.strip()
                if text: self.msg_queue.put(text)
        except Exception: pass
        finally:
            if self.running: self.msg_queue.put("__CLOSE__")

    def check_queue(self):
        try:
            while True:
                msg = self.msg_queue.get_nowait()
                if msg == "__CLOSE__":
                    self.close_app()
                    return
                self.label.config(text=msg)
                self.last_update_time = time.time()
        except queue.Empty: pass
        if self.running: self.root.after(50, self.check_queue)

    def cleanup_check(self):
        if time.time() - self.last_update_time > (CLEANUP_MS / 1000.0):
            current_text = self.label.cget("text")
            if current_text != "": self.label.config(text="")
        if self.running: self.root.after(1000, self.cleanup_check)

    def close_app(self):
        self.running = False
        self.root.destroy()
        sys.exit(0)

if __name__ == "__main__":
    try:
        root = tk.Tk()
        app = SubtitleOverlay(root)
        root.mainloop()
    except Exception: pass
```

### 10. mock_vicidial.py
```python
import tkinter as tk
import random

class MockVicidial:
    def __init__(self, root):
        self.root = root
        self.root.title("Agent web client - Google Chrome")
        self.root.geometry("600x400")
        
        self.status_var = tk.StringVar(value="STATUS: READY")
        self.phone_var = tk.StringVar(value="(555) 000-0000")
        self.name_var = tk.StringVar(value="John Doe")
        
        tk.Label(root, text="VICIDIAL SYSTEM", font=("Arial", 20, "bold")).pack(pady=10)
        tk.Label(root, textvariable=self.status_var, font=("Courier", 14), fg="red").pack(pady=5)
        
        frame = tk.Frame(root)
        frame.pack(pady=20)
        tk.Label(frame, text="First Name:").grid(row=0, column=0)
        tk.Entry(frame, textvariable=self.name_var).grid(row=0, column=1)
        tk.Label(frame, text="Phone:").grid(row=1, column=0)
        tk.Entry(frame, textvariable=self.phone_var).grid(row=1, column=1)
        
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=30)
        tk.Button(btn_frame, text="📞 Nueva Llamada", command=self.new_call, bg="#4CAF50", fg="white").pack(side=tk.LEFT, padx=10)
        tk.Button(btn_frame, text="⛔ Colgar", command=self.hangup, bg="#f44336", fg="white").pack(side=tk.LEFT, padx=10)
        
        self.calls = [
            {"phone": "(212) 555-0199", "name": "Alice Smith"},
            {"phone": "(310) 555-0145", "name": "Bob Jones"}
        ]

    def new_call(self):
        call = random.choice(self.calls)
        self.status_var.set("STATUS: INCALL")
        self.phone_var.set(call["phone"])
        self.name_var.set(call["name"])
        self.root.title(f"Agent web client - Google Chrome - {call['phone']}")

    def hangup(self):
        self.status_var.set("STATUS: DISPO")
        self.phone_var.set("(000) 000-0000")
        
if __name__ == "__main__":
    root = tk.Tk()
    app = MockVicidial(root)
    root.mainloop()
```

### 11. config.json
```json
{
    "deepgram_api_key": "DEEPGRAM_API_KEY",
    "vicidial_url": "https://vicidial.example.com",
    "monitor_region": [0,0,1920,1080],
    "mode": "test"
}
```

### 12. requirements.txt
```text
websockets
sounddevice
numpy
python-dotenv
uiautomation
streamlit
pandas
```
