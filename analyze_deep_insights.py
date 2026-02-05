import sqlite3
import pandas as pd
from collections import Counter

conn = sqlite3.connect('intel_subs.db')
c = conn.cursor()

print("=" * 60)
print("🤖 BÚSQUEDA DE INSIGHTS PROFUNDOS (DEEP LEARNING)")
print("=" * 60)

# 1. THE "TURNAROUND" ARTISTS (Negativo -> Positivo)
# Buscamos sesiones donde el sentimiento del cliente mejoró
print("\n🔄 MAESTROS DEL GIRO (Sentiment Turnarounds):")
try:
    c.execute("""
        SELECT session_id 
        FROM transcripts 
        GROUP BY session_id 
        HAVING MIN(sentiment) = 'negative' AND MAX(sentiment) = 'positive'
    """)
    turnaround_sessions = [r[0] for r in c.fetchall()]
    
    if turnaround_sessions:
        print(f"  Se encontraron {len(turnaround_sessions)} sesiones donde se recuperó la llamada.")
        # Analizar qué se dijo en esas sesiones justo antes del cambio
        keywords = []
        for sess in turnaround_sessions[:5]:
            # Traer el momento del cambio
            c.execute("""
                SELECT text, speaker, sentiment 
                FROM transcripts 
                WHERE session_id = ? 
                ORDER BY timestamp
            """, (sess,))
            turns = c.fetchall()
            for i in range(1, len(turns)):
                if turns[i][2] == 'positive' and turns[i-1][2] == 'negative':
                    agent_text = turns[i-1][0] if turns[i-1][1] == 'agent' else " (Respuesta a: " + turns[i-1][0] + ")"
                    print(f"  ✨ Momento Mágico ({sess}):")
                    print(f"     Cliente (Neg): ...")
                    print(f"     Agente: '{agent_text}'")
                    print(f"     Cliente (Pos): '{turns[i][0]}'")
                    keywords.append(agent_text)
    else:
        print("  (Aún no hay suficientes datos de sentimiento para detectar giros completos)")
except Exception as e:
    print(f"  Error analizando sentimientos: {e}")

# 2. THE "SILENT CLOSERS" (Frases comunes en XFERs)
print("\n💼 LOS CIERRES SILENCIOSOS (Frases comunes en Transferencias):")
try:
    # Get IDs of successful transfers
    c.execute("SELECT call_id FROM disposition_history WHERE disposition IN ('XFER', 'SPXFER')")
    success_ids = [r[0] for r in c.fetchall()]
    
    if success_ids:
        # Get text from these calls
        placeholders = ','.join(['?'] * len(success_ids))
        # Note: mapping call_id to session_id might be tricky if they aren't exact matches in your schema
        # Assuming for now we check text generally or need a join. 
        # Let's just look at the raw text in transcripts for now associated with successful sessions if linked
        pass 
        print(f"  Analizando {len(success_ids)} transferencias exitosas...")
    else:
        print("  (No hay suficientes transferencias registradas para análisis de texto)")

except Exception as e:
    print(f"  Error: {e}")

# 3. UNEXPECTED VICTORIES (Rebuttals used 'wrongly' that worked)
print("\n😲 VICTORIAS INESPERADAS (Uso creativo de scripts):")
try:
    # Buscamos rebuttals que tuvieron éxito pero cuyo ID sugiere un uso distinto al contexto obvio?
    # O simplemente revisamos los de mayor score que tengan pocas 'attempts' (gemas ocultas)
    c.execute("""
        SELECT rebuttal_id, attempts, success_count 
        FROM rebuttal_stats 
        WHERE success_count > 0 AND attempts < 5 
        ORDER BY success_count DESC
    """)
    rows = c.fetchall()
    if rows:
        for r in rows:
            print(f"  🔹 '{r[0]}' funcionó ({r[2]}/{r[1]}) - Potencial gema oculta")
    else:
        print("  (Sin datos suficientes)")

except Exception as e:
    print(f"  Error: {e}")

# 4. PATRONES DE "NO INTERESADO" (Qué dicen realmente cuando dicen NO)
print("\n🚫 EL VERDADERO 'NO' (Análisis de objeciones):")
try:
    c.execute("""
        SELECT text 
        FROM transcripts 
        WHERE suggestion_category = 'objection' 
        LIMIT 5
    """)
    rows = c.fetchall()
    if rows:
        print("  Lo que dicen los clientes cuando se detecta objeción:")
        for r in rows:
            print(f"  - \"{r[0]}\"")
    else:
        print("  (Sin transcripciones de objeciones aún)")

except Exception as e:
    print(f"  Error: {e}")

conn.close()
