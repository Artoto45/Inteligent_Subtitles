
import sqlite3
import re
from datetime import datetime, timedelta

DB_FILE = "intel_subs.db"
TARGET_ID = "7654817011"

def format_phone_for_session(raw_id):
    # Assumes raw_id is 10 digits
    if len(raw_id) == 10:
        return f"({raw_id[:3]}){raw_id[3:6]}-{raw_id[6:]}"
    return raw_id

def main():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    
    print(f"REPORT FOR CALL ID: {TARGET_ID}")
    print("="*60)
    
    # 1. Get Disposition Data
    c.execute(f"SELECT * FROM disposition_history WHERE call_id = ?", (TARGET_ID,))
    dispo_row = c.fetchone()
    
    if dispo_row:
        cols = [d[0] for d in c.description]
        dispo_data = dict(zip(cols, dispo_row))
        print(f"📊 DISPOSITION DETAILS")
        for k, v in dispo_data.items():
            if k != 'metadata':
                print(f"  {k.ljust(20)}: {v}")
    else:
        print("❌ Disposition record not found.")
        dispo_data = None

    print("-" * 40)
    
    # 2. Find Transcripts using Session ID Match
    # Try to verify via common formats
    formatted_id = format_phone_for_session(TARGET_ID)
    search_pattern = f"%{formatted_id}%"
    
    print(f"\n📝 TRANSCRIPTS (Searching Session ID like '{formatted_id}')")
    
    try:
        c.execute("""
            SELECT timestamp, speaker, text, sentiment 
            FROM transcripts 
            WHERE session_id LIKE ? 
            ORDER BY id ASC
        """, (search_pattern,))
        
        transcripts = c.fetchall()
        
        if transcripts:
            print(f"  Found {len(transcripts)} lines.")
            print("-" * 40)
            for t in transcripts:
                print(f"  [{t[0]}] {t[1]} ({t[3] or 'N/A'}): {t[2]}")
        else:
            print("  ❌ No transcripts found matching the ID pattern.")
            # Fallback to time window if dispo existed
            if dispo_data:
                dispo_time_str = dispo_data['timestamp']
                dispo_time = datetime.fromisoformat(dispo_time_str)
                # Adjust for potential UTC offset in transcripts (Approx +5h)
                # If local is 11:52, UTC is 16:52.
                utc_dispo_time = dispo_time + timedelta(hours=5)
                start_window = utc_dispo_time - timedelta(minutes=45)
                # Extend end window slightly for lag
                end_window = utc_dispo_time + timedelta(minutes=5)
                
                print(f"\n  Checking fallback time window > {start_window.isoformat()} (UTC est)")
                
                c.execute("""
                    SELECT timestamp, speaker, text 
                    FROM transcripts 
                    WHERE timestamp BETWEEN ? AND ?
                    ORDER BY timestamp ASC
                """, (start_window.isoformat(), end_window.isoformat()))
                fallback_transcripts = c.fetchall()
                if fallback_transcripts:
                     print(f"  Found {len(fallback_transcripts)} lines in time window.")
                     print("-" * 40)
                     for t in fallback_transcripts:
                        print(f"  [TIME] [{t[0]}] {t[1]}: {t[2]}")
                else:
                    print("  ❌ Still no transcripts found in UTC time window.")

    except Exception as e:
         print(f"  Error querying transcripts: {e}")

    conn.close()

if __name__ == "__main__":
    main()
