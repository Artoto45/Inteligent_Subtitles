from src.ai.rebuttal_engine import RebuttalEngine
import sys
import time
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def verify():
    print("--- Verificando Generación de Rebuttals (Latencia) ---")
    
    # 1. Inicializar Motor
    try:
        t_start_init = time.perf_counter()
        engine = RebuttalEngine()
        t_end_init = time.perf_counter()
        print(f"✅ Motor de Rebuttal inicializado en {(t_end_init - t_start_init)*1000:.2f}ms")
    except Exception as e:
        print(f"❌ Error inicializando motor: {e}")
        return

    # 2. Frases de Prueba del Usuario
    test_phrases = [
        "Estoy apurado, si le soy sincero.", 
        "Creo que se confundieron de persona.",
        "No me suena de nada.",
        "¿De dónde sacaron mis datos?",
        "Sinceramente, mi agenda está explotada, imposible hoy. (Prueba Semántica)"
    ]

    print(f"\nProbando {len(test_phrases)} frases específicas...")

    for text in test_phrases:
        print(f"\n🔎 Input: '{text}'")
        
        # Medir Latencia
        t0 = time.perf_counter()
        result = engine.process(text)
        t1 = time.perf_counter()
        
        latency_ms = (t1 - t0) * 1000
        
        if result:
            print(f"   ✅ REBUTTAL GENERADO en {latency_ms:.2f} ms:")
            print(f"      - ID: {result['id']}")
            print(f"      - Categoría: {result['category']}")
            print(f"      - Fuente: {result['source']}")
            print(f"      - Texto: {result['suggestion']}")
        else:
            print(f"   ❌ NO SE GENERÓ REBUTTAL ({latency_ms:.2f} ms)")

if __name__ == "__main__":
    verify()
