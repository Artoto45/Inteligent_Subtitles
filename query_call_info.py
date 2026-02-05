
import sqlite3
import sys
import json

DB_FILE = "intel_subs.db"
TARGET_ID = "7163535768"

def format_metadata(meta_str):
    try:
        data = json.loads(meta_str)
        return json.dumps(data, indent=2)
    except:
        return meta_str

def search_call():
    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()
        
        print(f"--- Searching for Call ID: {TARGET_ID} ---")
        
        # 1. Search for specific ID
        query = f"SELECT * FROM disposition_history WHERE call_id LIKE '%{TARGET_ID}%' OR disposition_call_id LIKE '%{TARGET_ID}%'"
        c.execute(query)
        rows = c.fetchall()
        
        cols = [description[0] for description in c.description]
        
        if rows:
            print(f"✅ Found {len(rows)} record(s):\n")
            for row in rows:
                print("="*40)
                for i, col in enumerate(cols):
                    val = row[i]
                    if col == 'metadata' and val:
                        val = format_metadata(val)
                    print(f"{col.upper()}: {val}")
                print("="*40)
        else:
            print("❌ No specific record found.")

        # 2. Show RECENT entries to diagnose fallback behavior
        print("\n\n--- Most Recent 5 Dispositions ---")
        c.execute("SELECT * FROM disposition_history ORDER BY timestamp DESC LIMIT 5")
        recent_rows = c.fetchall()
        
        if recent_rows:
            for row in recent_rows:
                print("-" * 20)
                # Just print key fields for brevity
                # Adjust index based on schema, but safe way is by name if we mapped it, 
                # here we'll just print ID, Dispo, CallID, Time
                # Assumed order: id, disposition, call_id... check schema from cols
                
                # Dynamic mapping
                row_dict = {cols[i]: row[i] for i in range(len(cols))}
                print(f"Time: {row_dict.get('timestamp')}")
                print(f"Dispo: {row_dict.get('disposition')}")
                print(f"Call ID: {row_dict.get('call_id')}")
        else:
            print("No recent records found in DB.")

        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    search_call()
