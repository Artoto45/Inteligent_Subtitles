import sqlite3
import os
import json

db_path = "intel_subs.db"

def get_disposition(phone_number):
    if not os.path.exists(db_path):
        print("Database not found.")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print(f"🔍 Searching for disposition for phone: {phone_number}")

    # Search by phone in disposition_history
    # We use wildcards because formatted phone might vary
    query_num = f"%{phone_number}%"
    
    # Check if table exists first (it should)
    try:
        cursor.execute("SELECT * FROM disposition_history WHERE phone LIKE ? OR disposition_call_id LIKE ? ORDER BY timestamp DESC", (query_num, query_num))
        rows = cursor.fetchall()
        
        if not rows:
            print("❌ No disposition found for this number.")
            # Fallback: check recent entries to see what they look like
            cursor.execute("SELECT * FROM disposition_history ORDER BY timestamp DESC LIMIT 5")
            print("\nRecent Dispositions (for context):")
            for r in cursor.fetchall():
                 print(f" - {dict(r)}")
            return

        print(f"\n✅ Found {len(rows)} disposition records:")
        for r in rows:
            r_dict = dict(r)
            print(f"--------------------------------------------------")
            print(f"📌 Disposition: {r_dict['disposition']}")
            print(f"🕒 Timestamp:   {r_dict['timestamp']}")
            print(f"🆔 Call ID:     {r_dict['call_id']}")
            print(f"📞 Phone:       {r_dict['phone']}")
            print(f"👤 Agent:       {r_dict['agent_user']}")
            print(f"🏷️ Campaign:    {r_dict['campaign']}")
            
    except Exception as e:
        print(f"Error querying disposition_history: {e}")

    conn.close()

if __name__ == "__main__":
    # Remove formatting for broader search if needed, but keeping simple for now
    # We try both raw and formatted in SQL with LIKE
    get_disposition("4014031315")
