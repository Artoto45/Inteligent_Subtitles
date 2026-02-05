
import sqlite3
import pandas as pd
from datetime import datetime, timedelta

DB_FILE = "intel_subs.db"

def check_sentiment_health():
    conn = sqlite3.connect(DB_FILE)
    
    # Check last hour
    now_utc = datetime.utcnow()
    one_hour_ago = now_utc - timedelta(hours=1)
    
    print(f"--- SENTIMENT VALIDATION (Last 1 Hour) ---")
    print(f"From: {one_hour_ago.isoformat()} (UTC)")
    
    try:
        # Get distribution
        query = """
            SELECT sentiment, COUNT(*) as count 
            FROM transcripts 
            WHERE timestamp > ? 
            GROUP BY sentiment
        """
        df = pd.read_sql_query(query, conn, params=(one_hour_ago.isoformat(),))
        
        if not df.empty:
            print("\nSentiment Distribution:")
            print(df.to_string(index=False))
            
            total = df['count'].sum()
            errors = df[df['sentiment'] == 'error']['count'].sum() if 'error' in df['sentiment'].values else 0
            
            print("-" * 30)
            print(f"Total Lines Processed: {total}")
            print(f"Failed Analysis:       {errors}")
            
            if errors == 0:
                print("✅ STATUS: PERFECT. No 'error' labels found in the last hour.")
            else:
                print(f"⚠️ STATUS: PARTIAL. Found {errors} errors.")
        else:
            print("No transcripts found in the last hour to analyze.")

        # Show a few examples
        print("\n--- Recent Examples ---")
        ex_query = "SELECT timestamp, text, sentiment FROM transcripts ORDER BY id DESC LIMIT 5"
        ex_df = pd.read_sql_query(ex_query, conn)
        print(ex_df.to_string(index=False))
        
    except Exception as e:
        print(f"Error: {e}")
        
    conn.close()

if __name__ == "__main__":
    check_sentiment_health()
