
import sqlite3
from datetime import datetime
import pandas as pd

DB_FILE = "intel_subs.db"

def validate_timestamps():
    conn = sqlite3.connect(DB_FILE)
    
    print("--- Validating Timestamps in 'disposition_history' (Last 20) ---")
    
    df = pd.read_sql_query("SELECT id, call_id, timestamp, disposition FROM disposition_history ORDER BY id DESC LIMIT 20", conn)
    
    if df.empty:
        print("No records found.")
        return

    # Convert to datetime
    df['dt'] = pd.to_datetime(df['timestamp'])
    
    print(f"{'ID':<6} | {'Timestamp':<26} | {'Diff (s)':<10} | {'Call ID':<15} | {'Disp'}")
    print("-" * 80)
    
    prev_dt = None
    inconsistencies = 0
    
    # Iterate in reverse (chronological order for logic check)
    for index, row in df.iloc[::-1].iterrows():
        curr_dt = row['dt']
        diff = "N/A"
        
        if prev_dt is not None:
            delta = (curr_dt - prev_dt).total_seconds()
            diff = f"{delta:.2f}"
            
            # Check for negative diff (Time travel?)
            if delta < -1: # Allow small 1s buffer for clock skew/concurrency
                diff += " ⚠️"
                inconsistencies += 1
        
        print(f"{row['id']:<6} | {row['timestamp']:<26} | {diff:<10} | {row['call_id']:<15} | {row['disposition']}")
        prev_dt = curr_dt

    print("-" * 80)
    if inconsistencies > 0:
        print(f"❌ Found {inconsistencies} potential timestamp ordering inconsistencies (inserted out of order).")
    else:
        print("✅ No Chronological inconsistencies found in insertion order.")

    # Check against current time (simple check)
    sys_time = datetime.now()
    last_record_time = df.iloc[0]['dt']
    time_diff = abs((sys_time - last_record_time).total_seconds())
    
    print(f"\nSystem Time: {sys_time}")
    print(f"Last Record: {last_record_time}")
    print(f"Difference:  {time_diff:.2f} seconds")
    
    if time_diff > 3600: # 1 hour warning
        print("⚠️ Warning: Last record is more than 1 hour away from system time. Timezone issue?")
    else:
        print("✅ Timestamps appear to be in sync with local system time.")

    conn.close()

if __name__ == "__main__":
    validate_timestamps()
