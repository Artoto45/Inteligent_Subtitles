from src.ai.rebuttal_engine import RebuttalEngine
import sys
import time
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def verify_semantic():
    print("--- Prueba Aislada: Capa Semántica (OpenAI) ---")
    
    try:
        engine = RebuttalEngine()
    except Exception as e:
        print(f"❌ Error init: {e}")
        return

    # Esta frase NO tiene keywords exactos, requiere "entendimiento"
    text = "Sinceramente, mi agenda está explotada, imposible hoy."
    print(f"\n🔎 Input: '{text}'")

    # 1. Debug directo de scores
    print("\n--- DEBUG SCORES ---")
    input_vec = engine.semantic.get_embedding(text)
    if input_vec:
        best_score = -1
        best_id = None
        for rule_id, anchor in engine.semantic_candidates.items():
            anchor_vec = engine.semantic.get_embedding(anchor)
            score = engine.semantic.cosine_similarity(input_vec, anchor_vec)
            print(f"   [{rule_id}] Score: {score:.4f} (Anchor: '{anchor[:30]}...')")
            if score > best_score:
                best_score = score
                best_id = rule_id
        
        print(f"   🏆 Ganador: {best_id} con {best_score:.4f}")
    else:
        print("❌ No se pudo obtener vector del input.")

    # 2. Prueba normal
    print("\n--- PRUEBA PROCESS ---")
    t0 = time.perf_counter()
    result = engine.process(text)
    t1 = time.perf_counter()
    
    latency_ms = (t1 - t0) * 1000
    
    if result:
        print(f"   ✅ REBUTTAL GENERADO en {latency_ms:.2f} ms")
        print(f"      - ID: {result['id']}")
        print(f"      - Categoría: {result['category']}")
        print(f"      - Fuente: {result['source'].upper()}")
    else:
        print(f"   ❌ NO SE GENERÓ REBUTTAL ({latency_ms:.2f} ms)")

if __name__ == "__main__":
    verify_semantic()
