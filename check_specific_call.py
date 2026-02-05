
import sqlite3
import sys

DB_FILE = "intel_subs.db"
TARGET_ID = "6783577756"

def check_call():
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        print(f"--- Searching for Call ID: {TARGET_ID} ---")
        c.execute(f"SELECT * FROM disposition_history WHERE call_id LIKE '%{TARGET_ID}%' OR disposition_call_id LIKE '%{TARGET_ID}%'")
        rows = c.fetchall()
        
        if rows:
            print(f"✅ FOUND! {len(rows)} record(s):")
            for row in rows:
                print(row)
        else:
            print("❌ NOT FOUND.")

        print("\n--- Recent 5 Entries ---")
        c.execute("SELECT timestamp, disposition, call_id FROM disposition_history ORDER BY timestamp DESC LIMIT 5")
        recent = c.fetchall()
        for r in recent:
            print(f"[{r[0]}] {r[1]} | ID: {r[2]}")
            
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_call()
