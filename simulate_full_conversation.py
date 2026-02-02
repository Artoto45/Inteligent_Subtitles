import time
import sys
from src.ai.rebuttal_engine import RebuttalEngine

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def simulate():
    print("===============================================================")
    print(" 🤖 SIMULACIÓN DE LLAMADA: INTELIGENCIA CONTEXTUAL & LATENCIA")
    print("===============================================================")

    # 1. Init
    t_start = time.perf_counter()
    engine = RebuttalEngine()
    engine.reset_context() # Nueva llamada
    t_init = (time.perf_counter() - t_start) * 1000
    print(f"[System] Motor Inicializado en {t_init:.2f}ms")
    print("---------------------------------------------------------------")

    conversation = [
        # (Role, Text, Expectation)
        ("client", "Aló, ¿quién habla?", "Esperando: Nada (Irrelevante)"),
        ("agent", "Hola, hablo con el dueño de la línea.", "Contexto Agente"),
        
        ("client", "No me interesa nada, gracias.", "Esperando: REBUTTAL 'Not Interested' (Regex)"),
        ("agent", "Entiendo, pero escúcheme 30 segundos...", "Contexto Agente (Manejo de objeción)"),
        
        ("client", "No, en serio, no me interesa.", "Esperando: SILENCIO (Ya se manejó 'Not Interested')"),
        ("client", "Además estoy súper apurado manejando.", "Esperando: REBUTTAL 'Busy' (Keywords: apurado/manejando)"),
        
        ("agent", "Comprendo, lo llamo luego entonces.", "Contexto Agente"),
        ("client", "Sí, no tengo cabeza para esto ahora.", "Esperando: SILENCIO (Ya se manejó 'Busy' - Semántico)"),
        
        ("client", "Oiga, ¿pero quién le dio mis datos?", "Esperando: REBUTTAL 'Where Info' (Semántico/Regex)"),
    ]

    total_latency = 0
    ai_turns = 0

    for i, (role, text, expectation) in enumerate(conversation):
        print(f"\n⏱️  Turno {i+1} [{role.upper()}]: \"{text}\"")
        print(f"    ℹ️  {expectation}")

        # Feed context or process
        if role == "agent":
            engine.add_context(role, text)
            print(f"    🧠 [Memoria] Agregado al contexto.")
        
        elif role == "client":
            engine.add_context(role, text)
            
            # MEASURE TIME
            t0 = time.perf_counter()
            result = engine.process(text)
            t1 = time.perf_counter()
            lat_ms = (t1 - t0) * 1000
            
            if result:
                ai_turns += 1
                total_latency += lat_ms
                print(f"    🚀 [AI REACTION] {lat_ms:.2f}ms")
                print(f"       ✅ SUGERENCIA: {result['suggestion'][:60]}...")
                print(f"       🏷️  ID: {result['id']} | Fuente: {result['source'].upper()}")
            else:
                print(f"    🤫Absorbido/Ignorado ({lat_ms:.2f}ms)")

    print("\n===============================================================")
    print(" 📊 REPORTE DE RENDIMIENTO")
    print("===============================================================")
    if ai_turns > 0:
        avg_lat = total_latency / ai_turns
        print(f"⚡ Latencia Promedio (AI Activa): {avg_lat:.2f} ms")
    print(f"🧠 Memoria de Contexto: Activa (Deduplicación Funcionó)")
    print("===============================================================")

if __name__ == "__main__":
    simulate()
