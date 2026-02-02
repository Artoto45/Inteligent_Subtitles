import asyncio
import visual_extractor
import sys

import comtypes

def safe_visual_scan():
    """Wrapper to initialize COM in the worker thread."""
    try:
        comtypes.CoInitialize()
        return visual_extractor.get_vicidial_context()
    except Exception as e:
        # print(f"COM Error: {e}", file=sys.stderr)
        pass
    return None

async def monitor_loop(session_manager, interval=1.0):
    """
    Loop infinito que vigila cambios en la pantalla de Vicidial.
    Si detecta un nuevo Call ID, fuerza el cambio de sesión.
    """
    print("[Monitor] Iniciando vigilancia visual...", file=sys.stderr)
    last_detected_id = None
    
    while True:
        try:
            # 1. Escanear pantalla
            # Usamos safe_visual_scan para asegurar COM
            new_id = await asyncio.to_thread(safe_visual_scan)
            
            # 2. Lógica de Cambio
            if new_id:
                # Si es diferente al último visto Y diferente al actual del manager
                if new_id != last_detected_id and new_id != session_manager.current_session_id:
                    print(f"\n[Monitor] ¡CAMBIO DETECTADO! {session_manager.current_session_id} -> {new_id}", file=sys.stderr)
                    
                    # Cerrar anterior e iniciar nueva
                    session_manager.start_new_session(new_id)
                    last_detected_id = new_id
                    
                    # Feedback visual (esto se podría mandar al overlay si tuvieramos un canal de control)
                    print(f"--- NUEVA LLAMADA: {new_id} ---") 
            
            # Si no detecta nada (ej: ventana minimizada), mantenemos el último conocido o no hacemos nada.
            
        except Exception as e:
            print(f"[Monitor] Error leve: {e}", file=sys.stderr)
            
        # Esperar X segundos antes del próximo escaneo
        await asyncio.sleep(interval)
