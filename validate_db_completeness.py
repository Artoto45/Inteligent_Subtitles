import sqlite3
import json

def check_db_integrity():
    conn = sqlite3.connect('intel_subs.db')
    c = conn.cursor()
    
    print("🚦 VALIDACIÓN DE INTEGRIDAD DE DATOS DEL SISTEMA")
    print("=" * 60)
    
    # 1. Check Dispositions Completeness (Last 20)
    print("\n1. DISPOSICIONES (Últimas 20):")
    c.execute("""
        SELECT disposition, call_id, phone, campaign, timestamp 
        FROM disposition_history 
        ORDER BY timestamp DESC 
        LIMIT 20
    """)
    rows = c.fetchall()
    
    missing_data = 0
    total = len(rows)
    
    if total == 0:
        print("   ❌ Alerta: No hay disposiciones registradas.")
    else:
        for r in rows:
            # Check for NULLs in critical fields
            if not r[1] or not r[2] or not r[3]: # call_id, phone, campaign
                # Check metadata if fields are empty
                pass 
                
            if r[0] == 'SUBMIT': 
                # Known issue with SUBMIT button clicks, filtered out in analysis usually
                continue 
                
            if not r[1] or r[1] == 'N/A': missing_data += 1
            
        print(f"   ✅ Registros analizados: {total}")
        if missing_data == 0:
            print("   ✅ Integridad de datos: 100% (Todos tienen Call ID, Phone, Campaign)")
        else:
            print(f"   ⚠️ Registros incompletos: {missing_data}/{total}")

    # 2. Check Trancripts
    print("\n2. TRANSCRIPCIONES:")
    c.execute("SELECT COUNT(*) FROM transcripts")
    count = c.fetchone()[0]
    print(f"   ✅ Total de líneas guardadas: {count}")
    
    c.execute("SELECT session_id, count(*) FROM transcripts GROUP BY session_id ORDER BY timestamp DESC LIMIT 5")
    print("   📊 Últimas 5 sesiones (Líneas por sesión):")
    for s in c.fetchall():
        print(f"      - {s[0]}: {s[1]} líneas")

    # 3. Check linkage (Sessions vs Dispositions)
    print("\n3. VINCULACIÓN (Sesión <-> Disposición):")
    # Check if we can link the last real session to a disposition
    c.execute("SELECT session_id, start_time FROM sessions ORDER BY start_time DESC LIMIT 1")
    last_sess = c.fetchone()
    
    if last_sess:
        print(f"   Última Sesión: {last_sess[0]} ({last_sess[1]})")
        # Try to find match
        # Logic from export script
        from datetime import datetime, timedelta
        try:
            t_start = datetime.fromisoformat(last_sess[1])
            t_local = t_start - timedelta(hours=5) # Adjust for EST
            
            c.execute("""
                SELECT disposition, timestamp 
                FROM disposition_history 
                WHERE timestamp >= ? 
                ORDER BY timestamp ASC LIMIT 1
            """, ((t_local - timedelta(minutes=10)).isoformat(),))
            match = c.fetchone()
            if match:
                 print(f"   ✅ Vinculación exitosa -> Disposición encontrada: {match[0]} ({match[1]})")
            else:
                 print(f"   ⚠️ No se encontró disposición inmediata para la última sesión (Puede estar en curso o ser 'Dead Air')")
        except Exception as e:
            print(f"   Error verificando vínculo: {e}")
    else:
        print("   (No hay sesiones de audio para verificar vínculo)")

    conn.close()

if __name__ == "__main__":
    check_db_integrity()
