
import sqlite3
import pandas as pd

try:
    conn = sqlite3.connect('intel_subs.db')
    # Use LIKE because session_id format is Call-(XXX)XXX-XXXX
    query = "SELECT timestamp, speaker, text FROM transcripts WHERE session_id LIKE '%(413)222-8276%' LIMIT 10"
    df = pd.read_sql_query(query, conn)
    print(df.to_string())
except Exception as e:
    print(e)
