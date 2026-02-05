import sqlite3

conn = sqlite3.connect('intel_subs.db')
c = conn.cursor()

print("=" * 60)
print("🧠 AUTONOMOUS LEARNING REPORT")
print("=" * 60)

# 1. Check tables that exist
print("\n📊 Available Learning Tables:")
c.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = [r[0] for r in c.fetchall()]
for t in tables:
    c.execute(f"SELECT COUNT(*) FROM {t}")
    count = c.fetchone()[0]
    print(f"  • {t}: {count} records")

# 2. Check rebuttal_stats schema
print("\n🎯 REBUTTAL STATS (Pattern Learning):")
try:
    c.execute("PRAGMA table_info(rebuttal_stats)")
    cols = [r[1] for r in c.fetchall()]
    print(f"  Columns: {cols}")
    
    c.execute("SELECT * FROM rebuttal_stats ORDER BY trigger_count DESC LIMIT 10")
    rows = c.fetchall()
    if rows:
        for r in rows:
            print(f"  {r}")
    else:
        print("  (No stats recorded yet)")
except Exception as e:
    print(f"  Error: {e}")

# 3. Check feedback_logs
print("\n👍👎 FEEDBACK LOGS (Explicit User Feedback):")
try:
    c.execute("PRAGMA table_info(feedback_logs)")
    cols = [r[1] for r in c.fetchall()]
    print(f"  Columns: {cols}")
    
    c.execute("SELECT * FROM feedback_logs ORDER BY timestamp DESC LIMIT 5")
    rows = c.fetchall()
    if rows:
        for r in rows:
            print(f"  {r}")
    else:
        print("  (No feedback recorded yet)")
except Exception as e:
    print(f"  Error: {e}")

# 4. Check implicit learning (sentiment deltas)
print("\n🔄 IMPLICIT LEARNING (Auto-graded from sentiment shifts):")
try:
    c.execute("SELECT feedback_type, COUNT(*) FROM feedback_logs GROUP BY feedback_type")
    rows = c.fetchall()
    if rows:
        for r in rows:
            print(f"  {r[0]}: {r[1]} events")
    else:
        print("  (No implicit feedback yet)")
except Exception as e:
    print(f"  Error: {e}")

# 5. Pattern discovery from transcripts
print("\n📝 PHRASE PATTERNS (From Transcripts with Suggestions):")
try:
    c.execute("""
        SELECT suggestion_category, COUNT(*) as freq 
        FROM transcripts 
        WHERE suggestion IS NOT NULL 
        GROUP BY suggestion_category 
        ORDER BY freq DESC LIMIT 10
    """)
    rows = c.fetchall()
    if rows:
        for cat, freq in rows:
            print(f"  {cat or 'uncategorized'}: {freq} triggers")
    else:
        print("  (No suggestions triggered yet)")
except Exception as e:
    print(f"  Error: {e}")

# 6. Transfer outcomes correlation
print("\n💼 TRANSFER OUTCOME PATTERNS:")
try:
    c.execute("""
        SELECT disposition, outcome, COUNT(*) 
        FROM transfer_log 
        GROUP BY disposition, outcome
    """)
    rows = c.fetchall()
    if rows:
        for disp, outcome, cnt in rows:
            print(f"  {disp} -> {outcome}: {cnt}")
    else:
        print("  (No transfers with outcomes yet)")
except Exception as e:
    print(f"  Error: {e}")

conn.close()
print("\n" + "=" * 60)
