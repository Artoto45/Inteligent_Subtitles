import sqlite3

conn = sqlite3.connect('intel_subs.db')
cur = conn.cursor()

# List all tables
print("="  * 60)
print("TABLAS EN LA BASE DE DATOS")
print("=" * 60)
cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
tables = cur.fetchall()
for table in tables:
    print(f"  - {table[0]}")

# Show last disposition with all details
print("\n" + "=" * 60)
print("ÚLTIMA DISPOSICIÓN GUARDADA")
print("=" * 60)
cur.execute("SELECT * FROM disposition_history ORDER BY timestamp DESC LIMIT 1")
row = cur.fetchone()

if row:
    cur.execute("PRAGMA table_info(disposition_history)")
    cols = [col[1] for col in cur.fetchall()]
    
    print()
    for i, col in enumerate(cols):
        if row[i] is not None:
            print(f"{col}: {row[i]}")
else:
    print("No hay disposiciones")

conn.close()
