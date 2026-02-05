import sqlite3
from datetime import datetime

conn = sqlite3.connect('intel_subs.db')
c = conn.cursor()

print("=" * 60)
print("🧠 INFORME DE APRENDIZAJE EMERGENTE (HOY)")
print(f"📅 Fecha: {datetime.now().strftime('%Y-%m-%d')}")
print("=" * 60)

# 1. REBUTTAL STATS (Corrected columns)
print("\n🎯 EFECTIVIDAD DE REBUTTALS (Que ha funcionado):")
print("-" * 60)
try:
    # Calculate conversion rate: success / attempts
    c.execute("""
        SELECT rebuttal_id, attempts, success_count, fail_count, 
               CAST(success_count AS FLOAT)/NULLIF(attempts, 0) as conversion_rate
        FROM rebuttal_stats 
        WHERE attempts > 0
        ORDER BY conversion_rate DESC, attempts DESC
        LIMIT 10
    """)
    rows = c.fetchall()
    
    if rows:
        print(f"{'REBUTTAL ID':<35} | {'ATTEMPTS':<10} | {'SUCCESS':<8} | {'RATE':<8}")
        print("-" * 75)
        for r in rows:
            rate = f"{r[4]*100:.1f}%" if r[4] is not None else "0.0%"
            print(f"{r[0]:<35} | {r[1]:<10} | {r[2]:<8} | {rate:<8}")
    else:
        print("  (Aún no hay suficientes datos de rebuttals)")
except Exception as e:
    print(f"Error reading rebuttal_stats: {e}")

# 2. FEEDBACK LOGS (Explicit learning from user)
print("\n👍 APRENDIZAJE POR FEEDBACK DIRECTO (Últimos eventos):")
print("-" * 60)
try:
    c.execute("""
        SELECT rebuttal_id, vote, timestamp 
        FROM feedback_logs 
        ORDER BY timestamp DESC 
        LIMIT 8
    """)
    rows = c.fetchall()
    if rows:
        for r in rows:
            vote_icon = "✅ POSITIVO" if r[1] > 0 else "❌ NEGATIVO"
            print(f"  [{r[2]}] {vote_icon}: {r[0]}")
    else:
        print("  (No hay feedback manual registrado)")
except Exception as e:
    print(f"Error reading feedback_logs: {e}")

# 3. PHRASE PATTERNS
print("\n📝 PATRONES DE CONVERSACIÓN DETECTADOS:")
print("-" * 60)
try:
    c.execute("""
        SELECT suggestion_category, COUNT(*) as freq 
        FROM transcripts 
        WHERE suggestion IS NOT NULL 
        GROUP BY suggestion_category 
        ORDER BY freq DESC LIMIT 5
    """)
    rows = c.fetchall()
    if rows:
        print("Categorías que más disparan sugerencias (Top 5):")
        for cat, freq in rows:
            cat_name = cat if cat else "General"
            print(f"  🔹 {cat_name.upper()}: {freq} veces")
    else:
        print("  (Sin patrones suficientes)")
except Exception as e:
    print(f"Error reading transcripts: {e}")

conn.close()
print("\n" + "=" * 60)
