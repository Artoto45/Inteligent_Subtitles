
import sqlite3
import sys

DB_FILE = "intel_subs.db"

def show_recent():
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        print("\n--- Most Recent 10 Dispositions ---")
        c.execute("SELECT timestamp, disposition, call_id FROM disposition_history ORDER BY timestamp DESC LIMIT 10")
        recent_rows = c.fetchall()
        
        if recent_rows:
            for row in recent_rows:
                ts, dispo, cid = row
                print(f"[{ts}] {dispo} | CallID: {cid}")
        else:
            print("No recent records found in DB.")

        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    show_recent()
