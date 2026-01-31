import subprocess
import sys
import time
import os
import signal
import auto_installer

def main():
    # 1. Verificar dependencias
    print("[Main] Verificando dependencias...")
    auto_installer.ensure_dependencies()

    # Rutas de los scripts
    base_dir = os.path.dirname(os.path.abspath(__file__))
    stream_script = os.path.join(base_dir, "dg_voicemeeter_stream.py")
    overlay_script = os.path.join(base_dir, "overlay_captions.py")

    print("[Main] Iniciando aplicación...")
    print("[Main] Presiona Ctrl+C en esta ventana para cerrar todo.")

    # 2. Iniciar procesos
    try:
        # Iniciar el proceso de audio (Backend)
        # Se usará PIPE para capturar su stdout y pasarlo al overlay
        audio_process = subprocess.Popen(
            [sys.executable, stream_script],
            stdout=subprocess.PIPE,
            stderr=sys.stderr, # Dejar pasar los logs de error a la consola
            bufsize=0 # Sin buffer para tiempo real
        )

        # Iniciar el proceso de overlay (Frontend) -> Recibe del stdout de audio_process
        overlay_process = subprocess.Popen(
            [sys.executable, overlay_script],
            stdin=audio_process.stdout,
            stdout=sys.stdout,
            stderr=sys.stderr
        )

        # Importante: Cerrar el extremo de escritura en el padre para que si audio muere, 
        # overlay reciba EOF.
        audio_process.stdout.close()

        # Esperar a que el usuario cierre la ventana de overlay (overlay_process termina)
        overlay_process.wait()

    except KeyboardInterrupt:
        print("\n[Main] Interrupción de usuario detectada.")
    except Exception as e:
        print(f"[Main] Error inesperado: {e}")
    finally:
        print("[Main] Cerrando procesos...")
        
        # Matar procesos si siguen vivos
        if 'overlay_process' in locals() and overlay_process.poll() is None:
            overlay_process.terminate()
        
        if 'audio_process' in locals() and audio_process.poll() is None:
            audio_process.terminate()
            
        print("[Main] Todo cerrado. Hasta luego.")

if __name__ == "__main__":
    main()
