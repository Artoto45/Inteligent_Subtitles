
import sqlite3
import os

DB_FILE = "intel_subs.db"

def check_data_density():
    if not os.path.exists(DB_FILE):
        print(f"ERROR: Database file '{DB_FILE}' not found.")
        return

    try:
        conn = sqlite3.connect(DB_FILE)
        c = conn.cursor()

        print(f"--- Data Density Check: {DB_FILE} ---")
        
        # Count total transcripts
        c.execute("SELECT COUNT(*) FROM transcripts")
        total = c.fetchone()[0]
        print(f"Total Transcripts: {total}")

        if total == 0:
            print("No data to analyze.")
            conn.close()
            return

        # Columns to check
        columns = [
            "phase", "speaker", "sentiment", "suggestion", 
            "suggestion_id", "suggestion_category", 
            "suggestion_source", "suggestion_pattern"
        ]

        print("\n[Column Fill Rates]")
        for col in columns:
            try:
                c.execute(f"SELECT COUNT(*) FROM transcripts WHERE {col} IS NOT NULL AND {col} != ''")
                count = c.fetchone()[0]
                percentage = (count / total) * 100
                print(f"{col}: {count}/{total} ({percentage:.1f}%)")
                
                # Show a sample if low but not zero
                if 0 < count < 5:
                    c.execute(f"SELECT {col} FROM transcripts WHERE {col} IS NOT NULL LIMIT 3")
                    print(f"   Samples: {[r[0] for r in c.fetchall()]}")
            except Exception as e:
                print(f"{col}: ERROR ({e})")

        print("\n[Recent Rows Snapshot]")
        c.execute("SELECT id, text, sentiment, suggestion, suggestion_category FROM transcripts ORDER BY id DESC LIMIT 10")
        for r in c.fetchall():
            print(f"ID {r[0]}: Text='{r[1][:20]}...' | Sent={r[2]} | Sugg={str(r[3])[:10]}... | Cat={r[4]}")

        conn.close()
    except Exception as e:
        print(f"Error checking DB: {e}")

if __name__ == "__main__":
    check_data_density()
