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

def simulate_operation_en():
    print("===============================================================")
    print(" 🏭 OPERATIONAL SIMULATION: ENGLISH CYCLE")
    print("===============================================================")
    
    # 1. SETUP
    log("Initializing components...")
    session = SessionManager()
    engine = RebuttalEngine()
    
    # 2. NEW CALL
    call_id = session.start_new_session("SIM-EN-2024")
    engine.reset_context() 
    log(f"📞 New Call Started: {call_id} (Clean Context)")
    
    # ------------------------------------------------------------------
    # SCENE 1: THE GATEKEEPER
    # ------------------------------------------------------------------
    log("\n--- SCENE 1: THE GATEKEEPER ---")
    
    # CUSTOMER: "He is not here right now" (Gatekeeper)
    text_1 = "He is not here right now, he went to work."
    log(f"👤 Customer: '{text_1}' (Sentiment: Neutral)")
    
    # AI Process
    res_1 = engine.process(text_1, sentiment="neutral")
    
    if res_1:
        log(f"🤖 AI Detected: {res_1['id']} -> SUGGESTS: \"{res_1['suggestion'][:60]}...\"")
    else:
        log("❌ FAILURE: AI should have detected Gatekeeper.")

    # ------------------------------------------------------------------
    # SCENE 2: AGENT RESPONSE & IMPLICIT LEARNING
    # ------------------------------------------------------------------
    log("\n--- SCENE 2: AGENT RESPONSE & CUSTOMER IMPROVEMENT ---")
    
    # AGENTE: Uses suggestion (Pivot)
    agent_text = "I understand. Maybe you can help me then..."
    log(f"🎧 Agent: \"{agent_text}\"")
    engine.add_context("agent", agent_text) 
    
    # CUSTOMER: Reacts POSITIVELY (Should trigger +1 VOTE)
    text_2 = "Oh okay, yes, I am his wife. Tell me."
    log(f"👤 Customer: '{text_2}' (Sentiment: POSITIVE)")
    
    # Save transcription (Implicit Learning Magic)
    session.save_transcription(text_2, sentiment="positive")
    
    # Check for vote
    if session.last_rebuttal_id is None: 
         log("✅ LEARNING: System detected improvement and AUTO-VOTED +1.")
    else:
         log("⚠️ ALERT: Vote check failed (or logic is different).")

    # ------------------------------------------------------------------
    # SCENE 3: DEDUPLICATION
    # ------------------------------------------------------------------
    log("\n--- SCENE 3: DEDUPLICATION ---")
    
    # CUSTOMER: Repeats that he is not there
    text_3 = "Like I said, he is not here."
    log(f"👤 Customer: '{text_3}' (Repetition)")
    
    res_3 = engine.process(text_3)
    if res_3:
        log(f"❌ FAILURE: AI suggested '{res_3['id']}' again (Should remain silent).")
    else:
        log("✅ SMART SILENCE: AI detected repeated objection.")

    # ------------------------------------------------------------------
    # SCENE 4: WRONG NUMBER (NUANCE)
    # ------------------------------------------------------------------
    log("\n--- SCENE 4: WRONG NUMBER ---")
    
    # CUSTOMER: Says "Wrong number"
    text_4 = "Hey, but this is not his number. You have the wrong number."
    log(f"👤 Customer: '{text_4}'")
    
    res_4 = engine.process(text_4)
    if res_4 and res_4['id'].startswith('wrong_number'):
        log(f"🤖 AI Detected Fatal: {res_4['id']} -> \"{res_4['suggestion'][:60]}...\"")
    else:
        log(f"❌ FAILURE. Detected: {res_4['id'] if res_4 else 'Nothing'}")

    log("\n===============================================================")
    log("🏁 SIMULATION FINISHED")

if __name__ == "__main__":
    simulate_operation_en()
