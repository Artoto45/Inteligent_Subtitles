import sqlite3

try:
    conn = sqlite3.connect('intel_subs.db')
    cur = conn.cursor()

    print("=" * 60)
    print("📋 FASES DETECTADAS EN CONVERSACIONES")
    print("=" * 60)

    # Get distinct phases
    cur.execute("SELECT DISTINCT phase FROM transcripts WHERE phase IS NOT NULL AND phase != ''")
    phases = cur.fetchall()

    if not phases:
        print("❌ No se han detectado fases en las transcripciones aún.")
    else:
        for phase in phases:
            print(f"  🔹 {phase[0]}")

    # Get a sample flow from the last suitable session
    print("\n" + "=" * 60)
    print("🔎 EJEMPLO DE FLUJO DE FASES (Última Sesión)")
    print("=" * 60)

    # Find a session that actually has phases
    cur.execute('''
        SELECT session_id 
        FROM transcripts 
        WHERE phase IS NOT NULL AND phase != '' 
        ORDER BY timestamp DESC 
        LIMIT 1
    ''')
    session = cur.fetchone()

    if session:
        session_id = session[0]
        print(f"🔑 Session ID: {session_id}\n")
        
        cur.execute('''
            SELECT timestamp, speaker, phase, text 
            FROM transcripts 
            WHERE session_id = ? 
            ORDER BY timestamp
        ''', (session_id,))
        
        rows = cur.fetchall()
        
        current_phase = None
        for ts, speaker, phase, text in rows:
            # Print phase header if it changes
            if phase and phase != current_phase:
                print(f"\n🚀 --- INICIO FASE: {phase} ---")
                current_phase = phase
            
            # Truncate text for display
            display_text = (text[:60] + '...') if len(text) > 60 else text
            phase_label = f"[{phase}]" if phase else "[Unknown]"
            
            print(f"[{ts}] {speaker}: {display_text}")
    else:
        print("No se encontró ninguna sesión con fases registradas.")

except Exception as e:
    print(f"Error: {e}")
finally:
    if 'conn' in locals():
        conn.close()
