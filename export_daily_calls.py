import sqlite3
import csv
import io
from datetime import datetime
import json

def get_today_calls_csv():
    conn = sqlite3.connect('intel_subs.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # Get today's date prefix (YYYY-MM-DD)
    today = datetime.now().strftime('%Y-%m-%d')
    print(f"Exportando llamadas para fecha: {today}")
    
    # 1. Get all sessions from today
    c.execute("""
        SELECT session_id, start_time, end_time, total_kewords, outcome 
        FROM sessions 
        WHERE start_time LIKE ? 
        ORDER BY start_time DESC
    """, (f'{today}%',))
    sessions = c.fetchall()
    
    output = io.StringIO()
    writer = csv.writer(output)
    
    # Header
    writer.writerow([
        'Date', 'Time', 'Session ID', 'Disposition', 'Call ID (VICI)', 
        'Phone', 'Campaign', 'Duration (Min)', 'Keywords', 
        'Full Conversation', 'Metadata'
    ])
    
    count = 0
    for sess in sessions:
        sess_id = sess['session_id']
        start_time_str = sess['start_time']
        
        # 2. Get Full Transcription
        c.execute("""
            SELECT timestamp, speaker, text 
            FROM transcripts 
            WHERE session_id = ? 
            ORDER BY timestamp
        """, (sess_id,))
        transcripts = c.fetchall()
        
        full_text = []
        for t in transcripts:
            # Format: [Speaker]: Text
            full_text.append(f"[{t['speaker']}]: {t['text']}")
        conversation_block = "\n".join(full_text)
        
        # 3. Find Matching Disposition (Closest timestamp after session start)
        # Session times are UTC, Dispositions are Local (EST = UTC-5)
        # We need to convert session start time to local time for matching
        
        try:
            # Parse UTC session time
            t_sess_utc = datetime.fromisoformat(start_time_str)
            
            # Simple manual adjustment for EST (-5 hours) 
            # Ideally this uses pytz/zoneinfo but we want to avoid external deps if possible
            # or just use the offset we observed
            from datetime import timedelta
            t_sess_local = t_sess_utc - timedelta(hours=5)
            
            # Search for disposition starting from slightly before the call started (just in case)
            # and up to 1 hour after
            search_start = (t_sess_local - timedelta(minutes=5)).isoformat()
            
            c.execute("""
                SELECT disposition, call_id, phone, campaign, metadata, timestamp
                FROM disposition_history 
                WHERE timestamp >= ? 
                ORDER BY timestamp ASC 
                LIMIT 1
            """, (search_start,))
            dispo = c.fetchone()
            
            disposition_val = "N/A"
            vici_call_id = "N/A"
            phone = "N/A"
            campaign = "N/A"
            metadata = "{}"
            
            if dispo:
                t_dispo = datetime.fromisoformat(dispo['timestamp'])
                
                # Calculate difference between Adjusted Session Start and Disposition Time
                delta = (t_dispo - t_sess_local).total_seconds()
                
                # Check if it's within a reasonable window (e.g., 0 to 60 mins)
                # We allow a small negative delta (-5 mins) just in case of clock drifts
                if -300 <= delta <= 3600: 
                    disposition_val = dispo['disposition']
                    vici_call_id = dispo['call_id']
                    phone = dispo['phone'] or "N/A"
                    campaign = dispo['campaign'] or "N/A"
                    metadata = dispo['metadata']
        except Exception as e:
            print(f"Error matching disposition: {e}")
            disposition_val = "Error"
        
        # Calculate duration if possible
        duration = "Unknown"
        if sess['end_time']:
            try:
                t1 = datetime.fromisoformat(sess['start_time'])
                t2 = datetime.fromisoformat(sess['end_time'])
                diff = t2 - t1
                duration = f"{diff.total_seconds()/60:.1f}"
            except:
                pass
                
        # Write row
        writer.writerow([
            today,
            start_time_str.split(' ')[1] if ' ' in start_time_str else start_time_str,
            sess_id,
            disposition_val,
            vici_call_id,
            phone,
            campaign,
            duration,
            sess['total_kewords'],
            conversation_block,
            metadata
        ])
        count += 1
        
    conn.close()
    return output.getvalue(), count

if __name__ == "__main__":
    csv_content, total = get_today_calls_csv()
    
    filename = f"daily_report_{datetime.now().strftime('%Y%m%d')}.csv"
    with open(filename, "w", encoding="utf-8", newline="") as f:
        f.write(csv_content)
        
    print(f"\n✅ REPORTE GENERADO: {filename}")
    print(f"📊 Total de llamadas procesadas: {total}")
    print("\n🔽 CONTENIDO CSV (Primeras líneas para vista previa):")
    print("-" * 50)
    print("\n".join(csv_content.splitlines()[:5]))
    print("...")
