import sqlite3
import os

db_path = "intel_subs.db"

def inspect_db():
    if not os.path.exists(db_path):
        print(f"Database file {db_path} not found.")
        return

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # List tables
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print("Tables:", tables)

    for table in tables:
        table_name = table[0]
        print(f"\nSchema for {table_name}:")
        cursor.execute(f"PRAGMA table_info({table_name})")
        columns = cursor.fetchall()
        for col in columns:
            print(col)
        
        # Try to find the number in this table if it has text columns
        print(f"\nSearching for '8326220249' in {table_name}...")
        try:
            # Construct a query checking all columns (naive)
            # or just 'session_id' if guessed correctly
            cursor.execute(f"SELECT * FROM {table_name} LIMIT 1")
            rows = cursor.fetchall()
            if rows:
                print(f"Sample row: {rows[0]}")
            
            # Specific search for the number
            # Assuming typical columns like 'id', 'session_id', 'text'
            param = '%8326220249%'
            
            # Build query dynamically for text columns? Too complex.
            # Let's just try searching session_id if it exists
            col_names = [c[1] for c in columns]
            if 'session_id' in col_names:
                cursor.execute(f"SELECT * FROM {table_name} WHERE session_id LIKE ?", (param,))
                matches = cursor.fetchall()
                if matches:
                    print(f"Found {len(matches)} matches in {table_name} (session_id mismatch)")
                    for m in matches[:5]: print(m)
            
            # Also search in transcript text if applicable
            if 'text' in col_names:
                 cursor.execute(f"SELECT * FROM {table_name} WHERE text LIKE ?", (param,))
                 matches = cursor.fetchall()
                 if matches:
                     print(f"Found {len(matches)} matches in text content")

        except Exception as e:
            print(f"Search failed for {table_name}: {e}")

    conn.close()

if __name__ == "__main__":
    inspect_db()
