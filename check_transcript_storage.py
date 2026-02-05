
import sqlite3
import pandas as pd

DB_FILE = "intel_subs.db"

def check_transcripts():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    # Check Schema
    print("--- Table Schema: transcripts ---")
    c.execute("PRAGMA table_info(transcripts)")
    schema = c.fetchall()
    for col in schema:
        print(col)
        
    print("\n--- Last 5 Saved Transcripts ---")
    try:
        df = pd.read_sql_query("SELECT id, timestamp, speaker, text, session_id FROM transcripts ORDER BY id DESC LIMIT 5", conn)
        if not df.empty:
            print(df.to_string())
            last_time = df.iloc[0]['timestamp']
            print(f"\nLast transcript saved at: {last_time}")
            
            # Check distinct session_ids recently
            print("\n--- Recent Session IDs ---")
            df_sess = pd.read_sql_query("SELECT DISTINCT session_id FROM transcripts ORDER BY id DESC LIMIT 5", conn)
            print(df_sess)
            
        else:
            print("❌ No transcripts found in the table.")
            
    except Exception as e:
        print(f"Error reading transcripts: {e}")
        
    conn.close()

if __name__ == "__main__":
    check_transcripts()
