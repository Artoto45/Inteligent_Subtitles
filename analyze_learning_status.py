import sqlite3
import os
import pandas as pd

db_path = "intel_subs.db"

def analyze_learning():
    if not os.path.exists(db_path):
        print("Database not found.")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    print("🧠 Analyzing System Learning Status...\n")

    # 1. Check Rebuttal Stats (Explicit Learning)
    print("--- Rebuttal Stats (Top 10 by Usage) ---")
    try:
        # Check if table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='rebuttal_stats'")
        if cursor.fetchone():
            cursor.execute("""
                SELECT rebuttal_id, usage_count, success_count, failure_count, score, last_updated 
                FROM rebuttal_stats 
                ORDER BY last_updated DESC 
                LIMIT 10
            """)
            rows = cursor.fetchall()
            if rows:
                for r in rows:
                    print(f"ID: {r['rebuttal_id']:<20} | Score: {r['score']:.2f} | Used: {r['usage_count']} | +{r['success_count']} / -{r['failure_count']} | Last Upd: {r['last_updated']}")
            else:
                print("No stats usage recorded yet.")
        else:
            print("Table 'rebuttal_stats' does not exist.")
    except Exception as e:
        print(f"Error reading rebuttal_stats: {e}")

    # 2. Check Feedback Logs (Recent Learning Events)
    print("\n--- Recent Feedback Events (Last 10) ---")
    try:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='feedback_logs'")
        if cursor.fetchone():
            cursor.execute("""
                SELECT * FROM feedback_logs 
                ORDER BY timestamp DESC 
                LIMIT 10
            """)
            rows = cursor.fetchall()
            if rows:
                for r in rows:
                    r_dict = dict(r)
                    print(f"[{r_dict['timestamp']}] Session: {r_dict.get('session_id', 'N/A')} | Rebuttal: {r_dict.get('rebuttal_id', 'N/A')} | Vote: {r_dict.get('vote')}")
            else:
                print("No feedback events logged yet.")
        else:
             print("Table 'feedback_logs' does not exist.")
    except Exception as e:
        print(f"Error reading feedback_logs: {e}")

    # 3. Check Phrase Conversion Stats
    print("\n--- Phrase Conversion Stats (Top 5) ---")
    try:
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='phrase_conversion_stats'")
        if cursor.fetchone():
            cursor.execute("SELECT * FROM phrase_conversion_stats ORDER BY conversion_rate DESC LIMIT 5")
            rows = cursor.fetchall()
            if rows:
                for r in rows:
                    print(dict(r))
            else:
                 print("No conversion stats yet.")
    except Exception as e:
         print(f"Error reading phrase_conversion_stats: {e}")

    conn.close()

if __name__ == "__main__":
    analyze_learning()
