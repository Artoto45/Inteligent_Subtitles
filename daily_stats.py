import sqlite3
import os
from datetime import datetime
import statistics

db_path = "intel_subs.db"

def get_daily_stats():
    if not os.path.exists(db_path):
        print("Database not found.")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # Define today
    today_str = datetime.now().strftime("%Y-%m-%d")
    print(f"📊 Statistics for Today ({today_str})\n")

    # 1. Session Stats
    # Assuming start_time format is 'YYYY-MM-DD HH:MM:SS...'
    cursor.execute("SELECT start_time, end_time FROM sessions WHERE start_time LIKE ?", (f"{today_str}%",))
    sessions = cursor.fetchall()

    total_calls = len(sessions)
    durations = []

    for s in sessions:
        if s['start_time'] and s['end_time']:
            try:
                # Handle potential milliseconds
                start = datetime.fromisoformat(s['start_time'])
                end = datetime.fromisoformat(s['end_time'])
                duration = (end - start).total_seconds()
                durations.append(duration)
            except ValueError:
                pass # Parse error or invalid format

    avg_duration = statistics.mean(durations) if durations else 0
    max_duration = max(durations) if durations else 0
    total_duration = sum(durations)

    print(f"📞 Total Calls:      {total_calls}")
    if total_calls > 0:
        print(f"⏱️ Avg Duration:     {avg_duration:.1f} sec")
        print(f"⏱️ Max Duration:     {max_duration:.1f} sec")
        print(f"⏱️ Total Airtime:    {total_duration/60:.1f} min")
    
    # 2. Disposition Stats
    print("\n📋 Disposition Breakdown:")
    cursor.execute("""
        SELECT disposition, COUNT(*) as count 
        FROM disposition_history 
        WHERE timestamp LIKE ? 
        GROUP BY disposition 
        ORDER BY count DESC
    """, (f"{today_str}%",))
    
    dispos = cursor.fetchall()
    if dispos:
        for d in dispos:
            print(f"   - {d['disposition'] or 'Unknown'}: {d['count']}")
    else:
        print("   (No dispositions recorded today)")

    # 3. Transfer Outcomes (if available)
    print("\n🔄 Transfer Outcomes:")
    # Assuming transfer_log has timestamp
    cursor.execute("""
        SELECT outcome, COUNT(*) as count 
        FROM transfer_log 
        WHERE timestamp LIKE ? 
        GROUP BY outcome
    """, (f"{today_str}%",))
    transfers = cursor.fetchall()
    if transfers:
         for t in transfers:
            print(f"   - {t['outcome']}: {t['count']}")
    else:
        print("   (No transfers recorded today)")

    conn.close()

if __name__ == "__main__":
    get_daily_stats()
