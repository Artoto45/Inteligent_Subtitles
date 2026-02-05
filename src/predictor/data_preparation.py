import sqlite3
import pandas as pd
import os
import sys

# Define outcomes mapping
# 1 = Positive (Transfer/Sale), 0 = Negative (NI, DNC, etc)
POSITIVE_OUTCOMES = {'XFER', 'SPXFER', 'SALE', 'PDSALE', 'Transfer - Conference'}

def get_db_connection():
    # Assuming run from project root
    db_path = 'intel_subs.db'
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Database not found at {db_path}")
    return sqlite3.connect(db_path)

def extract_training_data(output_file='training_data.csv', limit_seconds=45):
    """
    Extracts first N seconds of client text per session and joins with disposition.
    """
    conn = get_db_connection()
    
    print("⏳ Extracting data from intel_subs.db...")
    
    # 1. Get Dispositions (Ground Truth)
    # We prioritize disposition_history as it has the final button click
    query_dispos = """
    SELECT call_id, disposition, timestamp as dispo_time 
    FROM disposition_history 
    WHERE disposition IS NOT NULL
    """
    df_dispos = pd.read_sql_query(query_dispos, conn)
    
    # 2. Get Transcripts (Features)
    # We fetch ALL transcripts first, then filter in pandas for easier logic
    # getting session_id, text, timestamp, speaker
    query_trans = """
    SELECT session_id, text, timestamp, speaker 
    FROM transcripts
    WHERE text IS NOT NULL AND text != ''
    """
    df_trans = pd.read_sql_query(query_trans, conn)
    
    conn.close()
    
    if df_dispos.empty or df_trans.empty:
        print("❌ No data found in DB.")
        return False

    print(f"📊 Raw Data: {len(df_dispos)} dispositions, {len(df_trans)} transcript lines")

    # 3. Match Logic (Session ID <-> Call ID)
    # Current matching logic in export script uses time windows because IDs might mismatch 
    # (VICI Call ID vs Internal Session ID). 
    # For training, we need strong links.
    # Let's try to link via timestamps if IDs don't match directly.
    # However, 'disposition_history' has 'call_id' which might be the VICI ID.
    # 'sessions' table might link them?
    
    # Let's aggregate transcripts by session_id first
    # Sort by time
    df_trans['timestamp'] = pd.to_datetime(df_trans['timestamp'])
    df_trans = df_trans.sort_values('timestamp')
    
    dataset = []
    
    # Group by session
    for session_id, group in df_trans.groupby('session_id'):
        if group.empty: continue
        
        # Get start time of session
        start_time = group['timestamp'].iloc[0]
        
        # Filter: Only first `limit_seconds` (e.g. 45s)
        # enough to detect intent, but not the whole call
        cutoff = start_time + pd.Timedelta(seconds=limit_seconds)
        
        # Filter: Only CLIENT text? Or both?
        # Usually both gives context, but Client text has the "Not Interested" signal.
        # Let's take ALL text for context, formatted with prefixes
        early_text = group[group['timestamp'] <= cutoff]
        
        if early_text.empty: continue
        
        full_text = " ".join([f"[{row['speaker']}]: {row['text']}" for _, row in early_text.iterrows()])
        
        # Now find the label (Disposition)
        # We need to find a disposition that happened AFTER start_time and within ~1 hour
        # And hopefully matches some ID.
        
        # Simplify: Try fuzzy match by time if session_id string doesn't match call_id
        # (Export script logic: Session Time (UTC) vs Dispo Time (Local))
        
        # For simplicity in this script, we assume we can link them.
        # Let's check if 'call_id' in dispo history matches 'session_id' (unlikely directly).
        # We'll use the export script heuristic: Nearest Dispo in time.
        
        # Heuristic: Find dispo in df_dispos where dispo_time is > start_time - 5h (Local adjustment)
        # This is complex to vectorise. Let's loop.
        
        # Adjust session start to local approx (UTC - 5) for matching
        local_start = start_time - pd.Timedelta(hours=5) 
        
        # Look for dispo between local_start and local_start + 1h
        candidates = df_dispos[
            (pd.to_datetime(df_dispos['dispo_time']) >= local_start) & 
            (pd.to_datetime(df_dispos['dispo_time']) <= local_start + pd.Timedelta(hours=1))
        ]
        
        if not candidates.empty:
            # Take the closest
            # If multiple, take first
            outcome = candidates.iloc[0]['disposition']
            label = 1 if outcome in POSITIVE_OUTCOMES else 0
            
            dataset.append({
                'session_id': session_id,
                'text': full_text,
                'raw_disposition': outcome,
                'label': label,
                'duration_seconds': (early_text['timestamp'].iloc[-1] - start_time).total_seconds()
            })
            
    # Create Final DataFrame
    df_final = pd.DataFrame(dataset)
    
    if df_final.empty:
        print("⚠️ No matched sessions found for training.")
        return False
        
    print(f"✅ Matched {len(df_final)} sessions for training.")
    print("Sample:\n", df_final[['raw_disposition', 'label', 'text']].head(3))
    
    df_final.to_csv(output_file, index=False)
    print(f"💾 Saved to {output_file}")
    return True

if __name__ == "__main__":
    extract_training_data()
