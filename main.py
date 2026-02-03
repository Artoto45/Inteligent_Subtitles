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
    dispo_monitor_script = os.path.join(base_dir, "src", "oam", "disposition_monitor.py")

    print("[Main] Iniciando aplicación...")
    print("[Main] Presiona Ctrl+C en esta ventana para cerrar todo.")

    # 2. Iniciar procesos
    dashboard_process = None
    audio_process = None
    overlay_process = None
    mock_process = None
    dispo_process = None

    try:
        # 3. Cargar Configuración (PRIORIDAD 1)
        with open("config.json", "r") as f:
            config = json.load(f)
            mode = config.get("mode", "operation") # Launcher selection

        # 4. Configurar DB Environment (Usando Config)
        database.set_db_mode(mode)
        database.init_db() 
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
            
        # E) Disposition Monitor (v12.5 - Auto Capture)
        if mode in ["operation", "test"]:
            print("[Main] Lanzando Monitor de Disposiciones...", file=sys.stderr)
            try:
                dispo_process = subprocess.Popen(
                    [sys.executable, dispo_monitor_script],
                    stdout=sys.stdout, # Log to console
                    stderr=sys.stderr
                )
            except Exception as e:
                print(f"[Main] Error iniciando monitor: {e}", file=sys.stderr)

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
            
        if dispo_process is not None and dispo_process.poll() is None:
            dispo_process.terminate()
            
        print("[Main] Todo cerrado. Hasta luego.")

if __name__ == "__main__":
    main()
