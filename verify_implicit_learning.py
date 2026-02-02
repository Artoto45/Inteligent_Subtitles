from session_manager import SessionManager
from src.ai.rebuttal_engine import RebuttalEngine
from src.ai import stats_db
import sys
import time
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def verify_advanced_intelligence():
    print("--- Verificando Aprendizaje Implícito & Matices Semánticos ---")
    
    # 1. Setup
    session = SessionManager()
    sess_id = session.start_new_session("TEST-AUTO-LEARN")
    engine = RebuttalEngine()
    engine.reset_context()

    print(f"🆔 Sesión: {sess_id}")

    # =========================================================================
    # PRUEBA 1: Matices Semánticos ('Wrong Number' vs 'Third Party')
    # =========================================================================
    print("\n[1] Prueba de Matices ('Wrong Person' Split)")
    
    # Caso A: Gatekeeper (Third Party)
    text_gatekeeper = "Él no está ahora, salió a trabajar."
    res_gate = engine.process(text_gatekeeper)
    if res_gate and res_gate['id'].startswith('third_party'):
         print(f"   ✅ [Gatekeeper] Detectado correctamente: '{res_gate['id']}' -> {res_gate['suggestion'][:50]}...")
    else:
         print(f"   ❌ [Gatekeeper] FALLO. Detectado: {res_gate['id'] if res_gate else 'None'}")

    # Caso B: Wrong Number (Fatal)
    text_wrong = "No conozco a nadie con ese nombre, número equivocado."
    res_wrong = engine.process(text_wrong)
    if res_wrong and res_wrong['id'].startswith('wrong_number'):
         print(f"   ✅ [Wrong Num] Detectado correctamente: '{res_wrong['id']}' -> {res_wrong['suggestion'][:50]}...")
    else:
         print(f"   ❌ [Wrong Num] FALLO. Detectado: {res_wrong['id'] if res_wrong else 'None'}")


    # =========================================================================
    # PRUEBA 2: Aprendizaje Implícito (Auto-Voto)
    # =========================================================================
    print("\n[2] Prueba de Aprendizaje Automático (Sentiment Delta)")
    
    # Paso 1: Cliente Negativo (Trigger Rebuttal)
    print("   👉 Cliente enojado (Negative)...")
    # Simulamos que 'session' guarda el rebuttal generado
    # Forzamos un rebuttal ID para traquear
    rebuttal_test_id = "busy_reschedule" 
    
    session.save_transcription(
        text="Estoy muy ocupado, no moleste.",
        sentiment="negative",
        suggestion="Entiendo...",
        suggestion_id=rebuttal_test_id # El sistema 'sugirió' esto
    )
    
    # Check internal state
    if session.last_rebuttal_id == rebuttal_test_id:
         print("   ✅ SessionManager recuerda el último rebuttal.")
    else:
         print("   ❌ SessionManager olvidó el rebuttal.")

    # Paso 2: Cliente se calma (Positive) -> DEBE GENERAR VOTO +1
    print("   👉 Cliente se calma (Positive)...")
    session.save_transcription(
        text="Bueno, está bien, llámame mañana.",
        sentiment="positive"
    )

    # Paso 3: Verificar en DB si hubo voto
    conn = stats_db.get_connection()
    c = conn.cursor()
    c.execute("SELECT vote, rebuttal_id FROM feedback_logs WHERE session_id=? ORDER BY id DESC LIMIT 1", (sess_id,))
    row = c.fetchone()
    conn.close()

    if row and row[0] == 1 and row[1] == rebuttal_test_id:
        print(f"   ✅ ÉXITO TOTAL: El sistema se auto-votó +1 para '{rebuttal_test_id}'.")
        print("      (Causa: Sentimiento Negativo -> Positivo)")
    else:
        print(f"   ❌ FALLO: No se registró el voto automático. (Row: {row})")

if __name__ == "__main__":
    verify_advanced_intelligence()
