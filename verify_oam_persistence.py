import database
import session_manager
import sqlite3
import os

DB_FILE = "intel_subs_test.db"
database.set_db_mode("test")

def verify():
    print(f"Checking DB: {DB_FILE}")
    
    # 1. Init DB (Should trigger alter table)
    database.init_db()
    
    # 2. Check Schema
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("PRAGMA table_info(transcripts)")
    cols = [row[1] for row in c.fetchall()]
    print("Columns:", cols)
    
    required = ["suggestion_category", "suggestion_source", "suggestion_pattern"]
    missing = [r for r in required if r not in cols]
    
    if missing:
        print(f"❌ FAILED: Missing columns {missing}")
        return
    
    print("✅ Schema OK")
    
    # 3. Test Insert via SessionManager Facade
    sm = session_manager.SessionManager()
    sm.start_new_session("TEST_SESSION_OAM_V11")
    
    print("Inserting test transcript...")
    sm.save_transcription(
        text="No me interesa nada",
        confidence=0.99,
        speaker="client",
        sentiment="negative",
        suggestion="Prueba",
        suggestion_id="test_id",
        category="RESISTANCE_TEST",
        source="EXPLICIT_TEST",
        matched_pattern="regex_test"
    )
    
    # 4. Verify Data
    c.execute("SELECT suggestion_category, suggestion_source FROM transcripts WHERE session_id='TEST_SESSION_OAM_V11'")
    row = c.fetchone()
    print("Retrieved Row:", row)
    
    if row and row[0] == "RESISTANCE_TEST" and row[1] == "EXPLICIT_TEST":
        print("✅ DATA PERSISTENCE VERIFIED")
    else:
        print("❌ DATA MISMATCH OR MISSING")

    conn.close()

if __name__ == "__main__":
    try:
        if os.path.exists(DB_FILE):
            os.remove(DB_FILE) # Start clean for test
    except:
        pass
    verify()
