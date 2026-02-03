import sqlite3

conn = sqlite3.connect('intel_subs.db')
c = conn.cursor()

# Check transfer_log schema
print("=== transfer_log columns ===")
c.execute("PRAGMA table_info(transfer_log)")
for r in c.fetchall():
    print(f"  {r[1]}: {r[2]}")

# Query transfers today using disposition column (which stores XFER/SPXFER)
print("\n=== Transferencias HOY ===")
c.execute("""
    SELECT disposition, COUNT(*) 
    FROM transfer_log 
    WHERE date(timestamp, 'localtime') = date('now', 'localtime') 
    GROUP BY disposition
""")
rows = c.fetchall()
if rows:
    spa_count = 0
    eng_count = 0
    for r in rows:
        print(f"  {r[0]}: {r[1]}")
        if r[0] == 'SPXFER':
            spa_count = r[1]
        elif r[0] == 'XFER':
            eng_count = r[1]
    print(f"\n  ESPAÑOL (SPXFER): {spa_count}")
    print(f"  INGLÉS (XFER): {eng_count}")
    print(f"  TOTAL: {spa_count + eng_count}")
else:
    print("  No hay transferencias registradas hoy.")

conn.close()
