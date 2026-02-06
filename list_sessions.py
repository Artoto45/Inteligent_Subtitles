import sqlite3
import os

db_path = "intel_subs.db"

def list_recent_sessions():
    if not os.path.exists(db_path):
        print("Database not found.")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("🔍 Listing recent sessions (last 20):")
    cursor.execute("SELECT session_id, start_time FROM sessions ORDER BY start_time DESC LIMIT 20")
    sessions = cursor.fetchall()

    for s in sessions:
        print(f" - {s['session_id']} (Start: {s['start_time']})")
    
    conn.close()

if __name__ == "__main__":
    list_recent_sessions()
