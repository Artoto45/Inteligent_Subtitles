import os
import sys
from src.ai.semantic_engine import SemanticEngine
try:
    from dotenv import load_dotenv
    load_dotenv()
    print(f"[Debug] .env loaded. OPENAI_API_KEY present: {bool(os.getenv('OPENAI_API_KEY'))}")
except ImportError:
    print("[Debug] python-dotenv not installed or failed.")

def test_semantic():
    print("--- Diagnosticando Motor Semántico ---")
    
    engine = SemanticEngine()
    
    if not engine.enabled:
        print("❌ El motor se inició como DESACTIVADO (enabled=False).")
        print("   Causa más probable: No se detectó OPENAI_API_KEY en variables de entorno.")
        return

    print("✅ Motor activado. Intentando generar embedding de prueba...")
    
    try:
        vec = engine.get_embedding("Test de conexión")
        if vec and len(vec) == 1536:
            print("✅ ÉXITO: Embedding generado correctamente (1536 dimensiones).")
            
            # Test simple match
            candidates = {
                "busy": "estoy muy ocupado no puedo hablar",
                "not_interested": "no me interesa nada"
            }
            match = engine.find_match("ahora no tengo tiempo", candidates)
            print(f"🔍 Prueba de Match ('ahora no tengo tiempo'): {match}")
        else:
            print("❌ FALLO: La API respondió pero no trajo vector válido.")
            
    except Exception as e:
        print(f"❌ CRITICAL ERROR llamando a OpenAI: {e}")

if __name__ == "__main__":
    test_semantic()
