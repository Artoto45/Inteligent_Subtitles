import sqlite3

conn = sqlite3.connect('intel_subs.db')
cur = conn.cursor()

# List all tables
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()

print("=== Database Tables ===")
for table in tables:
    print(f"\n📋 Table: {table[0]}")
    cur.execute(f"PRAGMA table_info({table[0]})")
    columns = cur.fetchall()
    for col in columns:
        print(f"  - {col[1]} ({col[2]})")

conn.close()
