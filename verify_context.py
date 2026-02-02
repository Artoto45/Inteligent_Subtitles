from src.ai.rebuttal_engine import RebuttalEngine
import sys
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def verify_context():
    print("--- Verificando Inteligencia Contextual (Memoria) ---")
    
    engine = RebuttalEngine()
    engine.reset_context()

    # Turno 1: Cliente objeta (Wrong Person)
    text1 = "Creo que se confundieron de persona."
    print(f"\n1. Cliente: '{text1}'")
    result1 = engine.process(text1)
    if result1:
        print(f"   ✅ Rebuttal: {result1['suggestion'][:50]}...")
    else:
        print("   ❌ Error: Debería haber generado sugerencia.")

    # Turno 2: Agente responde (contexto)
    print("\n2. Agente: 'Disculpe, es verdad...'")
    engine.add_context("agent", "Disculpe, es verdad, bases antiguas.")

    # Turno 3: Cliente insiste (REPETIDO)
    text2 = "Sí, están equivocados."
    print(f"\n3. Cliente: '{text2}' (Insiste)")
    result2 = engine.process(text2) # Debería ser Wrong Person otra vez
    
    if result2:
        print(f"   ❌ FALLO: Generó sugerencia repetida: {result2['id']}")
    else:
        print("   ✅ ÉXITO: Silencio inteligente (Deduplicación activa).")

    # Turno 4: Cliente cambia tema (Busy)
    text3 = "Bueno, igual estoy ocupado."
    print(f"\n4. Cliente: '{text3}' (Nueva objeción)")
    result3 = engine.process(text3)
    
    if result3 and result3['id'] == 'busy':
        print(f"   ✅ ÉXITO: Nueva objeción detectada: {result3['suggestion'][:50]}...")
    else:
        print("   ❌ FALLO: No detectó la nueva objeción.")

if __name__ == "__main__":
    verify_context()
