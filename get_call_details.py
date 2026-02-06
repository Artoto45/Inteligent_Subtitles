import sqlite3
import os

db_path = "intel_subs.db"

def get_call_details(phone_number):
    if not os.path.exists(db_path):
        print("Database not found.")
        return

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Access columns by name
    cursor = conn.cursor()

    print(f"🔍 Searching for call data related to: {phone_number}")

    # 1. Find Session ID
    # Phone numbers usually appear in session_id like "Call-(832)208-2017" or similar
    # We search with wildcards
    query_num = f"%{phone_number}%"
    cursor.execute("SELECT * FROM sessions WHERE session_id LIKE ?", (query_num,))
    sessions = cursor.fetchall()

    if not sessions:
        print("❌ No session found for this number.")
        # Try finding it in transcripts just in case
        cursor.execute("SELECT DISTINCT session_id FROM transcripts WHERE text LIKE ?", (query_num,))
        related_sessions = cursor.fetchall()
        if related_sessions:
            print(f"Found {len(related_sessions)} sessions mentioning the number in text: {[s['session_id'] for s in related_sessions]}")
        conn.close()
        return

    for session in sessions:
        sid = session['session_id']
        start_time = dict(session).get('start_time', 'Unknown')
        end_time = dict(session).get('end_time', 'Unknown')
        print(f"\n==========================================")
        print(f"🆔 Session ID: {sid}")
        print(f"📅 Start: {start_time} | End: {end_time}")
        print(f"==========================================")

        # 2. Get Transcripts
        cursor.execute("SELECT * FROM transcripts WHERE session_id = ? ORDER BY timestamp ASC", (sid,))
        transcripts = cursor.fetchall()
        
        print(f"\n📝 Transcripts ({len(transcripts)} phrases):")
        print(f"{'Time':<20} | {'Speaker':<10} | {'Sent':<8} | {'Phase':<10} | Text")
        print("-" * 100)
        
        for t in transcripts:
            t_dict = dict(t)
            ts = t_dict['timestamp']
            spk = t_dict['speaker']
            sent = t_dict['sentiment'] or "-"
            phase = t_dict['phase'] or "-"
            text = t_dict['text']
            # Highlight AI suggestions if any
            sugg = t_dict.get('suggestion')
            
            print(f"{ts:<20} | {spk:<10} | {sent:<8} | {phase:<10} | {text}")
            if sugg:
                print(f"{' ':<20} | {'AI BOT':<10} | {'-':<8} | {'SUGGEST >':<10} | 💡 {sugg} (ID: {t_dict.get('suggestion_id')})")

        # 3. Check for specific events/stats
        cursor.execute("SELECT * FROM transfer_log WHERE session_id = ?", (sid,))
        transfers = cursor.fetchall()
        if transfers:
            print(f"\n🔄 Transfers Detected: {len(transfers)}")
            for tr in transfers:
                tr_dict = dict(tr)
                print(f"   - {tr_dict['timestamp']}: {tr_dict.get('outcome')} (Prob: {tr_dict.get('probability')})")

    conn.close()

if __name__ == "__main__":
    # We found the format is Call-(832)622-0249 -> Call-(504)717-5296 -> Call-(401)403-1315
    get_call_details("(401)403-1315")
