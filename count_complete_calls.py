
import sqlite3
import pandas as pd

DB_FILE = "intel_subs.db"

def format_phone_for_session(raw_id):
    # Assumes raw_id is 10 digits
    if len(raw_id) == 10 and raw_id.isdigit():
        return f"({raw_id[:3]}){raw_id[3:6]}-{raw_id[6:]}"
    return raw_id

def main():
    conn = sqlite3.connect(DB_FILE)
    
    print("--- CALL COMPLETENESS AUDIT ---")
    
    # 1. Get all unique REAL Call IDs from Disposition History
    query_dispo = """
        SELECT DISTINCT call_id, timestamp, disposition 
        FROM disposition_history 
        WHERE call_id NOT LIKE 'Gen-%' 
          AND call_id IS NOT NULL 
          AND length(call_id) >= 10
        ORDER BY timestamp DESC
    """
    df_dispos = pd.read_sql_query(query_dispo, conn)
    
    total_valid_dispos = len(df_dispos)
    print(f"Total Valid Disposition Records (Real IDs): {total_valid_dispos}")
    
    complete_calls = []
    incomplete_calls = []
    
    print(f"\nScanning {total_valid_dispos} records for transcripts...")
    print("-" * 60)
    print(f"{'Call ID':<15} | {'Disp Time':<20} | {'Status':<10} | {'Transcripts?'}")
    print("-" * 60)

    for index, row in df_dispos.iterrows():
        call_id = row['call_id']
        # Format ID to match Session ID in transcripts: 1234567890 -> (123)456-7890
        formatted_id = format_phone_for_session(call_id)
        
        # Check for transcripts
        # We use a LIKE check to match the number within the session_id string
        # e.g. session_id might be "Call-(123)456-7890"
        ts_query = "SELECT count(*) as cnt FROM transcripts WHERE session_id LIKE ?"
        cursor = conn.cursor()
        cursor.execute(ts_query, (f"%{formatted_id}%",))
        count = cursor.fetchone()[0]
        
        status = "✅ COMPLETE" if count > 0 else "⚠️ NO TEXT"
        
        print(f"{call_id:<15} | {row['timestamp']:<20} | {row['disposition'][:10]:<10} | {count}")
        
        if count > 0:
            complete_calls.append(call_id)
        else:
            incomplete_calls.append(call_id)

    print("-" * 60)
    print(f"\n📊 SUMMARY:")
    print(f"Total Real ID Dispositions: {total_valid_dispos}")
    print(f"Calls with Audio/Text Saved: {len(complete_calls)}")
    print(f"Calls Missing Transcripts:   {len(incomplete_calls)}")
    
    if complete_calls:
        print(f"\nLatest Complete Call IDs: {complete_calls[:5]}")

    conn.close()

if __name__ == "__main__":
    main()
