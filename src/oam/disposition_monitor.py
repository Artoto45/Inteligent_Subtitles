# src/oam/disposition_monitor.py
# v12.5: Automatic Disposition ID Monitoring
"""
This module monitors for the Vicidial disposition screen (green screen)
and automatically captures the Disposition Call ID when detected.
It links the captured ID to the current session's transcripts.
"""

import time
import sys
import os
import sqlite3
import re
import threading # Kept for compatibility but not used for main loop

# Add project root to path
base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../"))
if base_dir not in sys.path:
    sys.path.append(base_dir)

import database

try:
    import uiautomation as auto
except ImportError:
    auto = None
    print("[DispoMonitor] Warning: uiautomation not available", file=sys.stderr)


class DispositionMonitor:
    """
    Monitors for the Vicidial disposition screen and captures the Disposition ID.
    Links it to recent transcripts for correlation learning.
    """
    
    def __init__(self, poll_interval: float = 2.0):
        """
        Args:
            poll_interval: Seconds between screen checks
        """
        self.poll_interval = poll_interval
        self._running = False
        self._last_dispo_id = None
        self._current_dispo_id = None
        self._callbacks = []
        
    def add_callback(self, callback):
        """Add a callback function to be called when new disposition ID detected."""
        self._callbacks.append(callback)
        
    def get_current_disposition_id(self) -> str:
        """Get the most recently detected disposition ID."""
        return self._current_dispo_id
    
    def _detect_disposition_screen(self) -> str:
        """
        Try to detect the green disposition screen and extract the ID.
        Returns the Disposition ID or None.
        """
        if not auto:
            return None
            
        try:
            auto.SetGlobalSearchTimeout(1.5)
            
            # Look for Agent web client window
            window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Agent web client.*")
            if not window.Exists(0, 0.5):
                window = auto.WindowControl(searchDepth=1, RegexName="(?i).*Vicidial.*")
            
            if not window.Exists(0, 0.5):
                return None
            
            # Look for "DISPOSITION CALL" text
            dispo_el = window.TextControl(searchDepth=60, RegexName="(?i).*DISPOSITION.*CALL.*")
            
            if dispo_el.Exists(0, 1):
                text = dispo_el.Name
                # Extract ID: "DISPOSITION CALL : 4099163677"
                match = re.search(r'DISPOSITION\s*CALL\s*[:\s]*(\d+)', text, re.IGNORECASE)
                if match:
                    return match.group(1)
                    
        except Exception as e:
            # Silently fail - screen might not be visible
            pass
            
        return None
    
    def _link_to_transcripts(self, dispo_id: str):
        """
        Link the disposition ID to recent transcripts in the database.
        Updates transcripts that don't have a disposition_id yet.
        """
        try:
            conn = sqlite3.connect(database.get_db_file(), check_same_thread=False)
            c = conn.cursor()
            
            # Check if transcripts table has disposition_id column
            c.execute("PRAGMA table_info(transcripts)")
            columns = [row[1] for row in c.fetchall()]
            
            if 'disposition_id' not in columns:
                c.execute("ALTER TABLE transcripts ADD COLUMN disposition_id TEXT")
                conn.commit()
            
            # Update recent transcripts (last 5 minutes) that don't have a disposition_id
            c.execute("""
                UPDATE transcripts 
                SET disposition_id = ?
                WHERE disposition_id IS NULL 
                AND timestamp > datetime('now', '-5 minutes')
            """, (dispo_id,))
            
            updated = c.rowcount
            conn.commit()
            conn.close()
            
            if updated > 0:
                print(f"[DispoMonitor] Linked Disposition {dispo_id} to {updated} transcripts", file=sys.stderr)
                
        except Exception as e:
            print(f"[DispoMonitor] DB error linking transcripts: {e}", file=sys.stderr)

    def _link_to_transfers(self, dispo_id: str):
        """
        Link the disposition ID to recent transfers in transfer_log.
        Updates transfers that don't have a disposition_call_id in metadata.
        """
        try:
            conn = sqlite3.connect(database.get_db_file(), check_same_thread=False)
            c = conn.cursor()
            
            # Find recent transfers (last 5 mins)
            c.execute("""
                SELECT call_id, metadata FROM transfer_log 
                WHERE timestamp > datetime('now', '-5 minutes')
            """)
            rows = c.fetchall()
            
            updated_count = 0
            for call_id, metadata_json in rows:
                try:
                    meta = json.loads(metadata_json) if metadata_json else {}
                    
                    # Only update if missing dispo ID
                    if not meta.get("disposition_call_id"):
                        meta["disposition_call_id"] = dispo_id
                        
                        c.execute("""
                            UPDATE transfer_log 
                            SET metadata = ? 
                            WHERE call_id = ?
                        """, (json.dumps(meta), call_id))
                        updated_count += 1
                except:
                    continue
            
            conn.commit()
            conn.close()
            
            if updated_count > 0:
                print(f"[DispoMonitor] Linked Disposition {dispo_id} to {updated_count} transfers", file=sys.stderr)
                
        except Exception as e:
            print(f"[DispoMonitor] DB error linking transfers: {e}", file=sys.stderr)

    def _log_disposition_history(self, dispo_id: str):
        """
        v12.5: Log every detected disposition ID to history for retroactive analysis.
        """
        try:
            conn = sqlite3.connect(database.get_db_file(), check_same_thread=False)
            c = conn.cursor()
            
            c.execute("INSERT INTO disposition_history (disposition_call_id) VALUES (?)", (dispo_id,))
            
            conn.commit()
            conn.close()
            print(f"[DispoMonitor] 📜 Logged Disposition {dispo_id} to history", file=sys.stderr)
            
        except Exception as e:
            print(f"[DispoMonitor] DB error logging history: {e}", file=sys.stderr)
    
    def _monitor_loop(self):
        """Main monitoring loop running in Main Thread."""
        print("[DispoMonitor] Starting disposition monitor (Main Thread)...", file=sys.stderr)
        
        while self._running:
            try:
                dispo_id = self._detect_disposition_screen()
                
                if dispo_id and dispo_id != self._last_dispo_id:
                    # New disposition detected!
                    print(f"[DispoMonitor] 🟢 New Disposition ID detected: {dispo_id}", file=sys.stderr)
                    
                    self._current_dispo_id = dispo_id
                    self._last_dispo_id = dispo_id
                    
                    # 1. Log to full history (v12.5)
                    self._log_disposition_history(dispo_id)
                    
                    # 2. Link to recent transcripts
                    self._link_to_transcripts(dispo_id)
                    
                    # 3. Link to transfers
                    self._link_to_transfers(dispo_id)
                    
                    # Call callbacks
                    for cb in self._callbacks:
                        try:
                            cb(dispo_id)
                        except Exception as e:
                            print(f"[DispoMonitor] Callback error: {e}", file=sys.stderr)
                
            except Exception as e:
                print(f"[DispoMonitor] Error in monitor loop: {e}", file=sys.stderr)
            
            time.sleep(self.poll_interval)
        
        print("[DispoMonitor] Monitor stopped.", file=sys.stderr)
    
    def start(self):
        """Start the monitoring loop (Blocking)."""
        if self._running:
            return
            
        self._running = True
        # Run directly in main thread
        self._monitor_loop()
    
    def stop(self):
        """Stop the monitoring loop."""
        self._running = False


# Singleton instance for global access
_monitor_instance = None

def get_disposition_monitor() -> DispositionMonitor:
    """Get or create the singleton monitor instance."""
    global _monitor_instance
    if _monitor_instance is None:
        _monitor_instance = DispositionMonitor()
    return _monitor_instance


if __name__ == "__main__":
    print("[DispoMonitor] Starting Disposition Monitor Service...", file=sys.stderr)
    
    monitor = DispositionMonitor(poll_interval=2.0)
    
    try:
        # Blocking call
        monitor.start()
    except KeyboardInterrupt:
        monitor.stop()
        print("[DispoMonitor] Service stopped.", file=sys.stderr)
