import sqlite3
import database
import sys

def generate_report():
    """Genera un reporte estadístico de todas las sesiones."""
    conn = database.get_connection()
    c = conn.cursor()
    
    print("\n" + "█"*40)
    print("   ANÁLISIS DE RENDIMIENTO - DASHBOARD")
    print("█"*40 + "\n")
    
    # 1. Métricas Globales
    c.execute("SELECT COUNT(*), AVG(avg_confidence) FROM sessions")
    total_calls, global_conf = c.fetchone()
    if not total_calls:
        print("No hay datos suficientes para generar reporte.")
        return

    print(f"🔹 Total de Llamadas/Sesiones: {total_calls}")
    print(f"🔹 Calidad Promedio Global: {global_conf:.2%} \n")
    
    # 2. Top 5 Sesiones recientes
    print("--- ÚLTIMAS 5 SESIONES ---")
    print(f"{'ID SESIÓN':<20} | {'DURACIÓN':<10} | {'CALIDAD':<10} | {'FRASES'}")
    print("-" * 60)
    
    c.execute('''
        SELECT session_id, start_time, avg_confidence,
        (SELECT COUNT(*) FROM transcripts t WHERE t.session_id = s.session_id) as phrases
        FROM sessions s
        ORDER BY start_time DESC
        LIMIT 5
    ''')
    
    for row in c.fetchall():
        s_id, start, conf, phrases = row
        conf_str = f"{conf:.2%}" if conf else "N/A"
        print(f"{s_id:<20} | {str(start)[11:16]:<10} | {conf_str:<10} | {phrases}")
    
    # 3. Análisis de Palabras (Simple)
    print("\n--- ESTADÍSTICAS DE TRANSCRIPCIÓN ---")
    c.execute("SELECT COUNT(*) FROM transcripts")
    total_phrases = c.fetchone()[0]
    
    c.execute("SELECT SUM(LENGTH(text) - LENGTH(REPLACE(text, ' ', '')) + 1) FROM transcripts")
    approx_words = c.fetchone()[0]
    
    print(f"Total Frases Transcritas: {total_phrases}")
    print(f"Palabras Aprox. Procesadas: {approx_words}")
    
    if total_phrases > 0:
        words_per_phrase = approx_words / total_phrases
        print(f"Promedio Palabras/Frase: {words_per_phrase:.1f}")

    print("\n" + "="*40)

if __name__ == "__main__":
    generate_report()
