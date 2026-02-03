"""
Disposition Verification Script
Monitors and displays disposition_history entries in real-time
"""

import sqlite3
import time
import json
from datetime import datetime

def display_disposition(row):
    """Format and display a disposition entry"""
    id_, old_call_id, timestamp, disposition, call_id, lead_id, phone, campaign, agent, customer, source, metadata = row
    
    print("\n" + "="*80)
    print(f"🕒 {timestamp}")
    print(f"📋 Disposition: {disposition}")
    print(f"📞 Call ID: {call_id or old_call_id}")
    if phone:
        print(f"☎️  Phone: {phone}")
    if customer:
        print(f"👤 Customer: {customer}")
    if campaign:
        print(f"📊 Campaign: {campaign}")
    if agent:
        print(f"👨‍💼 Agent: {agent}")
    if lead_id:
        print(f"🆔 Lead ID: {lead_id}")
    print(f"🔌 Source: {source}")
    print("="*80)

def monitor_dispositions(watch=False):
    """Display recent dispositions, optionally watch for new ones"""
    conn = sqlite3.connect('intel_subs.db')
    cur = conn.cursor()
    
    if not watch:
        # Just show recent entries
        print("\n📊 Recent Dispositions (Last 10)")
        print("="*80)
        
        cur.execute("""
            SELECT * FROM disposition_history 
            ORDER BY timestamp DESC 
            LIMIT 10
        """)
        
        rows = cur.fetchall()
        if not rows:
            print("❌ No dispositions found")
        else:
            for row in reversed(rows):
                display_disposition(row)
        
        # Summary stats
        print("\n\n📈 Summary Statistics")
        print("="*80)
        
        cur.execute("""
            SELECT 
                disposition,
                COUNT(*) as count
            FROM disposition_history 
            WHERE DATE(timestamp) = DATE('now')
            GROUP BY disposition
            ORDER BY count DESC
        """)
        
        stats = cur.fetchall()
        if stats:
            print("Today's dispositions:")
            for dispo, count in stats:
                print(f"  • {dispo}: {count}")
        else:
            print("No dispositions recorded today")
            
    else:
        # Watch mode - monitor for new entries
        print("\n👀 Watching for new dispositions...")
        print("Press Ctrl+C to stop\n")
        
        # Get last ID
        cur.execute("SELECT MAX(id) FROM disposition_history")
        last_id = cur.fetchone()[0] or 0
        
        try:
            while True:
                cur.execute("""
                    SELECT * FROM disposition_history 
                    WHERE id > ?
                    ORDER BY id ASC
                """, (last_id,))
                
                new_rows = cur.fetchall()
                for row in new_rows:
                    display_disposition(row)
                    last_id = row[0]
                    print("✅ New disposition logged!")
                
                time.sleep(2)  # Check every 2 seconds
                
        except KeyboardInterrupt:
            print("\n\n👋 Stopped watching")
    
    conn.close()

if __name__ == "__main__":
    import sys
    
    watch_mode = "--watch" in sys.argv or "-w" in sys.argv
    
    if watch_mode:
        print("🔍 Disposition Monitor - Watch Mode")
    else:
        print("🔍 Disposition History Viewer")
    
    monitor_dispositions(watch=watch_mode)
    
    if not watch_mode:
        print("\n\n💡 TIP: Run with --watch to monitor new dispositions in real-time")
        print("   python verify_dispositions.py --watch")
