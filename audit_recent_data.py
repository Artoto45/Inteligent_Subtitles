
import sqlite3
import pandas as pd

DB_FILE = "intel_subs.db"

def audit_recent():
    conn = sqlite3.connect(DB_FILE)
    
    print("--- LAST 10 ENTRIES IN DISPOSITION_HISTORY ---")
    
    # Select all columns to see what might be missing
    df = pd.read_sql_query("SELECT * FROM disposition_history ORDER BY id DESC LIMIT 10", conn)
    
    if df.empty:
        print("No records found.")
    else:
        # Reorder columns for readability in CLI
        cols = ['id', 'timestamp', 'call_id', 'disposition', 'customer_name', 'lead_id']
        print(df[cols].to_string(index=False))
        
        print("\n--- FULL DATA FOR LAST ROW ---")
        print(df.iloc[0].to_string())

    conn.close()

if __name__ == "__main__":
    audit_recent()
