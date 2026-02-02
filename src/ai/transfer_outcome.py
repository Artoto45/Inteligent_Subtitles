import sqlite3
import datetime
import json
import uuid
import sys

# Centralized DB path from main database module
import database

# Blueprint v10.1 Section 3
ALLOWED_DISPOSITIONS = {
    "XFER", "SPXFER", "A", "BLANK", "CALLBK", 
    "DAIR", "DC", "DNC", "NI", "WN", "WRNGVE"
}

FORBIDDEN_DISPOSITIONS = {
    "SALE", "PDSALE", "CUSTO", "SPANIS", "N", "NP", "FLIP"
}

class TransferOutcomeModule:
    def __init__(self):
        self._init_db()

    def _get_conn(self):
        return sqlite3.connect(database.get_db_file(), check_same_thread=False)

    def _init_db(self):
        try:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute('''
                CREATE TABLE IF NOT EXISTS transfer_log (
                    call_id TEXT PRIMARY KEY,
                    timestamp DATETIME,
                    disposition TEXT,
                    outcome TEXT DEFAULT 'PENDING',
                    metadata JSON
                )
            ''')
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[TOM] DB Init Error: {e}", file=sys.stderr)

    def validate_disposition(self, disposition: str) -> bool:
        """
        Returns True if allowed. 
        Logs security warning if forbidden.
        """
        disp = disposition.upper()
        if disp in ALLOWED_DISPOSITIONS:
            return True
        if disp in FORBIDDEN_DISPOSITIONS:
            print(f"🛑 [SECURITY] BLOCKED FORBIDDEN DISPOSITION: {disp}", file=sys.stderr)
            return False
        
        # If unknown, allow but warn (Soft Validation)
        print(f"⚠️ [TOM] Unknown disposition '{disp}' allowed with warning.", file=sys.stderr)
        return True

    def register_transfer(self, disposition: str, metadata: dict = None):
        """
        Logs a transfer event. returns call_id.
        """
        if not self.validate_disposition(disposition):
            raise ValueError(f"Disposition '{disposition}' is FORBIDDEN.")

        call_id = str(uuid.uuid4())[:8]
        timestamp = datetime.datetime.now().isoformat()
        
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("""
            INSERT INTO transfer_log (call_id, timestamp, disposition, metadata)
            VALUES (?, ?, ?, ?)
        """, (call_id, timestamp, disposition.upper(), json.dumps(metadata or {})))
        conn.commit()
        conn.close()
        
        return call_id

    def list_pending(self):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("SELECT call_id, timestamp, disposition FROM transfer_log WHERE outcome='PENDING' ORDER BY timestamp DESC LIMIT 20")
        rows = c.fetchall()
        conn.close()
        return rows

    def update_outcome(self, call_id: str, new_outcome: str):
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("UPDATE transfer_log SET outcome = ? WHERE call_id = ?", (new_outcome, call_id))
        conn.commit()
        conn.close()
