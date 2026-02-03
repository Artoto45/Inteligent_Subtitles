"""
Database Migration: Enhance disposition_history table
Adds columns to capture complete disposition information from VICIdial
"""

import sqlite3
from datetime import datetime

def migrate_disposition_history():
    conn = sqlite3.connect('intel_subs.db')
    cur = conn.cursor()
    
    # Check current schema
    cur.execute("PRAGMA table_info(disposition_history)")
    existing_columns = [col[1] for col in cur.fetchall()]
    print(f"Current columns: {existing_columns}")
    
    # Add new columns if they don't exist
    columns_to_add = [
        ("disposition", "TEXT"),
        ("call_id", "TEXT"),
        ("lead_id", "TEXT"),
        ("phone", "TEXT"),
        ("campaign", "TEXT"),
        ("agent_user", "TEXT"),
        ("customer_name", "TEXT"),
        ("source", "TEXT DEFAULT 'unknown'"),
        ("metadata", "TEXT"),  # JSON as TEXT
    ]
    
    for col_name, col_type in columns_to_add:
        if col_name not in existing_columns:
            try:
                cur.execute(f"ALTER TABLE disposition_history ADD COLUMN {col_name} {col_type}")
                print(f"✅ Added column: {col_name}")
            except sqlite3.OperationalError as e:
                print(f"⚠️  Column {col_name} might already exist: {e}")
    
    conn.commit()
    
    # Verify final schema
    cur.execute("PRAGMA table_info(disposition_history)")
    final_columns = cur.fetchall()
    print("\n=== Final Schema ===")
    for col in final_columns:
        print(f"  {col[1]} ({col[2]})")
    
    conn.close()
    print("\n✅ Migration complete!")

if __name__ == "__main__":
    migrate_disposition_history()
