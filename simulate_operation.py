import time
import sys
from session_manager import SessionManager
from src.ai.rebuttal_engine import RebuttalEngine

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}")

def simulate_operation():
    print("===============================================================")
    print(" 🏭 SIMULACIÓN OPERATIVA: CICLO COMPLETO DE PROCESO")
    print("===============================================================")
    
    # 1. SETUP
    log("Iniciando componentes...")
    session = SessionManager()
    engine = RebuttalEngine()
    
    # 2. NUEVA LLAMADA
    call_id = session.start_new_session("SIM-LB-2024")
    engine.reset_context() 
    log(f"📞 Nueva Llamada Iniciada: {call_id} (Contexto Limpio)")
    
    # ------------------------------------------------------------------
    # ESCENA 1: EL GATEKEEPER
    # ------------------------------------------------------------------
    log("\n--- ESCENA 1: EL GATEKEEPER ---")
    
    # CLIENTE: "Él no está ahora" (Gatekeeper)
    text_1 = "El señor no se encuentra, salió a trabajar."
    log(f"👤 Cliente: '{text_1}' (Sentiment: Neutral)")
    
    # AI Process
    res_1 = engine.process(text_1, sentiment="neutral")
    
    # Guardamos en SessionManager (Simulando Runtime)
    session.save_transcription(
        text_1, sentiment="neutral", 
        suggestion=res_1["suggestion"] if res_1 else None,
        suggestion_id=res_1["id"] if res_1 else None
    )

    if res_1:
        log(f"🤖 AI Detectó: {res_1['id']} -> SUGIERE: \"{res_1['suggestion'][:60]}...\"")
    else:
        log("❌ FALLO: AI debió detectar Gatekeeper.")

    # ------------------------------------------------------------------
    # ESCENA 2: RESPUESTA DEL AGENTE & APRENDIZAJE IMPLÍCITO
    # ------------------------------------------------------------------
    log("\n--- ESCENA 2: AGENTE RESPONDE & CLIENTE MEJORA ---")
    
    # AGENTE: Usa la sugerencia (Pivot)
    agent_text = "Entiendo. Quizás usted pueda ayudarme entonces..."
    log(f"🎧 Agente: \"{agent_text}\"")
    engine.add_context("agent", agent_text) # Feed context
    
    # CLIENTE: Reacciona POSITIVO (Esto debe disparar VOTO +1)
    text_2 = "Ah bueno, sí, soy su esposa. Dígame."
    log(f"👤 Cliente: '{text_2}' (Sentiment: POSITIVE)")
    
    # Guardamos transcription (aquí ocurre la magia del auto-voto)
    session.save_transcription(text_2, sentiment="positive")
    
    # Verificamos si hubo voto
    if session.last_rebuttal_id is None: 
         # Si se reseteó a None es porque votó (según lógica implementada)
         votes = session.stats_db.get_connection().execute(
             "SELECT vote FROM feedback_logs WHERE session_id=? ORDER BY id DESC LIMIT 1", (call_id,)
         ).fetchone()
         if votes and votes[0] == 1:
             log("✅ APRENDIZAJE: El sistema detectó mejora y VOTÓ +1 automáticamente.")
         else:
             log("⚠️ ALERTA: No se encontró el voto en DB.")

    # ------------------------------------------------------------------
    # ESCENA 3: INTENTO DE REPETICIÓN (DEDUPLICACIÓN)
    # ------------------------------------------------------------------
    log("\n--- ESCENA 3: DEDUPLICACIÓN ---")
    
    # CLIENTE: Repite algo parecido a que no está
    text_3 = "Como le dije, él no está."
    log(f"👤 Cliente: '{text_3}' (Repetición)")
    
    res_3 = engine.process(text_3)
    if res_3:
        log(f"❌ FALLO: AI sugirió de nuevo '{res_3['id']}' (Debió callar).")
    else:
        log("✅ SILENCIO INTELIGENTE: AI detectó objeción repetida.")

    # ------------------------------------------------------------------
    # ESCENA 4: NÚMERO EQUIVOCADO (NUANCE)
    # ------------------------------------------------------------------
    log("\n--- ESCENA 4: CONFUSIÓN REAL ---")
    
    # CLIENTE: Dice "Número equivocado"
    text_4 = "Oiga, pero este no es el número de esa persona. Nada que ver."
    log(f"👤 Cliente: '{text_4}'")
    
    res_4 = engine.process(text_4)
    if res_4 and res_4['id'].startswith('wrong_number'):
        log(f"🤖 AI Detectó Fatal: {res_4['id']} -> \"{res_4['suggestion'][:60]}...\"")
    else:
        log(f"❌ FALLO. Detectó: {res_4['id'] if res_4 else 'Nothing'}")

    log("\n===============================================================")
    log("🏁 SIMULACIÓN FINALIZADA")

if __name__ == "__main__":
    simulate_operation()
