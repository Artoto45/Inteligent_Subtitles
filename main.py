import subprocess
import sys
import time
import os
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
    # FIX: Correctly launch Gateway for Chrome Extension (Port 8000)
    gateway_script = os.path.join(base_dir, "src", "oam", "gateway.py")

    print("[Main] Iniciando aplicación...")
    print("[Main] Presiona Ctrl+C en esta ventana para cerrar todo.")

    # 2. Iniciar procesos
    dashboard_process = None
    audio_process = None
    overlay_process = None
    mock_process = None
    gateway_process = None

    try:
        # 3. Cargar Configuración (PRIORIDAD 1)
        # 3. Cargar Configuración (PRIORIDAD 1)
        from src.config.settings import settings
        mode = settings.mode # Launcher overrides config.json/env if properly mapped, currently ENV or config.json backup in Settings class logic if we expand it. 
        # Actually Settings logic reads .env. Launcher writes config.json. 
        # For now, let's respect config.json ONLY for 'mode' if Settings didn't pick it up, 
        # BUT settings.py logic was: mode="operation" default or from env.
        # To respect Launcher selection (which writes to config.json), we might need to read config.json if we want the launcher to work "as is".
        
        # Hybrid Approach: Read config.json for MODE specifically because Launcher controls it.
        # Settings class doesn't auto-read config.json yet.
        try:
             with open("config.json", "r", encoding="utf-8") as f:
                config = json.load(f)
                mode = config.get("mode", settings.mode)
        except:
             mode = settings.mode

        # 4. Configurar DB Environment (Usando Config)
        database.set_db_mode(mode)
        database.init_db() 
        print(f"[Main] Modo detectado: {mode.upper()}")
        
        # 5. Iniciar Servidor de Métricas (Puerto 8000)
        # Note: If Gateway uses 8000, we need another port. Gateway logic uses 8000 too?
        # Let's check Gateway below.
        from src.utils.metrics import start_metrics_server
        try:
             start_metrics_server(port=9090) # Use 9090 for Prometheus
             print(f"[Main] Métricas expuestas en puerto 9090")
        except Exception as e:
             print(f"[Main] Error iniciando métricas: {e}")
        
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
            
        # E) Gateway Server (Port 8000 for Extension)
        if mode in ["operation", "test"]:
            print("[Main] Lanzando Gateway (Extension Listener)...", file=sys.stderr)
            try:
                gateway_process = subprocess.Popen(
                    [sys.executable, gateway_script],
                    stdout=sys.stdout, # Log to console
                    stderr=sys.stderr
                )
            except Exception as e:
                print(f"[Main] Error iniciando gateway: {e}", file=sys.stderr)

        # C) Audio (Backend)
        # PIPE stdout para capturar transcripciones en el Overlay
        # v18: Send startup_mode/config to stream if needed, but config.json handles it
        audio_process = subprocess.Popen(
            [sys.executable, stream_script],
            stdout=subprocess.PIPE,
            stderr=sys.stderr, # Mantener stderr visible para logs
            text=True,
            bufsize=1  # Line buffered
        )

        # D) Overlay (Frontend)
        overlay_process = subprocess.Popen(
            [sys.executable, overlay_script],
            stdin=audio_process.stdout,  # PIPE CONECTADO
            stdout=sys.stdout,
            stderr=sys.stderr,
            text=True
        )
        
        # Cerrar el lado del padre del pipe para permitir SIGPIPE si overlay muere
        audio_process.stdout.close() 

        # Esperar
        audio_process.wait()
        
        # --- PAUSE FOR REVIEW ---
        print("\n" + "="*60)
        print("[Main] ✅ Simulación/Audio finalizado.")
        print("[Main] ⏸️  El Dashboard sigue activo para que revises los resultados.")
        input("[Main] ⌨️  Presiona ENTER cuando estés listo para cerrar todo...")
        print("="*60 + "\n")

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
            
        if gateway_process is not None and gateway_process.poll() is None:
            gateway_process.terminate()
            
        print("[Main] Todo cerrado. Hasta luego.")

if __name__ == "__main__":
    main()
