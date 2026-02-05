import sqlite3
import json
from datetime import datetime

conn = sqlite3.connect('intel_subs.db')
cur = conn.cursor()

print("=" * 80)
print("📞 INFORMACIÓN COMPLETA DE LA ÚLTIMA LLAMADA")
print("=" * 80)

# Get latest session
# Correct columns: session_id, start_time, end_time, avg_confidence, total_kewords, outcome
cur.execute("SELECT session_id, start_time, end_time, avg_confidence, total_kewords, outcome FROM sessions ORDER BY start_time DESC LIMIT 1")
session = cur.fetchone()

if session:
    session_id, start_time, end_time, avg_conf, total_kw, outcome = session
    
    print(f"\n🔑 Session ID: {session_id}")
    print(f"⏰ Hora inicio: {start_time}")
    print(f"⏰ Hora fin: {end_time if end_time else 'En curso / No registrado'}")
    print(f"📊 Confianza promedio: {avg_conf if avg_conf else 'N/A'}")
    print(f"🔑 Keywords detectados: {total_kw if total_kw else 0}")
    print(f"📋 Outcome detectado (Audio): {outcome if outcome else 'N/A'}")
    
    # Get transcription
    # Assuming transcripts table has session_id, timestamp, speaker, text, confidence
    try:
        cur.execute('''
            SELECT timestamp, speaker, text, confidence 
            FROM transcripts 
            WHERE session_id = ? 
            ORDER BY timestamp ASC
        ''', (session_id,))
        transcription = cur.fetchall()
        
        print(f"\n📝 Líneas de transcripción: {len(transcription)}")
        
        if transcription:
            print(f"\n{'=' * 80}")
            print("💬 TRANSCRIPCIÓN COMPLETA")
            print("=" * 80)
            for ts, speaker, text, conf in transcription:
                conf_str = f" ({conf:.2f})" if conf else ""
                print(f"[{ts}] {speaker}{conf_str}: {text}")
            print(f"\n{'=' * 80}")
        else:
            print("\n💬 No hay transcripción disponible para esta sesión")
            
    except sqlite3.OperationalError as e:
        print(f"\n❌ Error al leer transcripciones: {e}")

else:
    print("\n❌ No hay sesiones de audio registradas en 'sessions'")

# Always show latest dispositions from Gateway
print(f"\n{'=' * 80}")
print("📊 ÚLTIMAS 3 DISPOSICIONES (GATEWAY/VICIDIAL)")
print("=" * 80)
try:
    cur.execute("SELECT disposition, call_id, timestamp, metadata FROM disposition_history ORDER BY timestamp DESC LIMIT 3")
    all_dispos = cur.fetchall()
    
    if all_dispos:
        for i, (disp, call_id, ts, meta) in enumerate(all_dispos, 1):
            print(f"\n#{i} - {ts}")
            print(f"   📋 {disp}")
            print(f"   📞 Call ID: {call_id}")
            # Try to parse metadata safely
            try:
                if meta:
                    metadata = json.loads(meta)
                    # Print interesting fields if they exist
                    if 'lead_id' in metadata: print(f"   👤 Lead ID: {metadata.get('lead_id')}")
                    if 'phone' in metadata: print(f"   📱 Phone: {metadata.get('phone')}")
                    if 'campaign' in metadata: print(f"   📢 Campaign: {metadata.get('campaign')}")
            except:
                print(f"   📦 Metadata raw: {meta[:50]}...")
    else:
        print("No hay disposiciones registradas.")
        
except sqlite3.OperationalError as e:
    print(f"Error leyendo disposition_history: {e}")

conn.close()
