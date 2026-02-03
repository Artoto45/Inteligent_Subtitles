# src/ai/transfer_correlation.py
# v12.5: Transfer-to-Sale Correlation Learning
"""
This module correlates agent phrases before transfers with eventual sale outcomes.
It enables the system to learn WHICH PHRASES lead to successful conversions.
"""

import sqlite3
import json
import hashlib
import datetime
import sys
from collections import defaultdict

# Centralized DB path
import database


class TransferCorrelationEngine:
    """
    Correlates pre-transfer agent phrases with sale outcomes.
    Learns which phrases have the highest conversion rates.
    """
    
    def __init__(self, context_window: int = 5):
        """
        Args:
            context_window: Number of agent phrases to capture before transfer
        """
        self.context_window = context_window
        self._init_db()
    
    def _get_conn(self):
        return sqlite3.connect(database.get_db_file(), check_same_thread=False)
    
    def _init_db(self):
        """Initialize correlation tables."""
        try:
            conn = self._get_conn()
            c = conn.cursor()
            
            # Add agent_phrases column to transfer_log if not exists
            c.execute("PRAGMA table_info(transfer_log)")
            columns = [row[1] for row in c.fetchall()]
            if 'agent_phrases' not in columns:
                c.execute("ALTER TABLE transfer_log ADD COLUMN agent_phrases TEXT")
            if 'session_id' not in columns:
                c.execute("ALTER TABLE transfer_log ADD COLUMN session_id TEXT")
            
            # Phrase conversion statistics table
            c.execute('''
                CREATE TABLE IF NOT EXISTS phrase_conversion_stats (
                    phrase_hash TEXT PRIMARY KEY,
                    phrase_text TEXT,
                    times_used INTEGER DEFAULT 0,
                    times_converted INTEGER DEFAULT 0,
                    conversion_rate REAL DEFAULT 0.0,
                    last_updated DATETIME
                )
            ''')
            
            # Phrase-to-transfer link table (for detailed analysis)
            c.execute('''
                CREATE TABLE IF NOT EXISTS phrase_transfer_link (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    transfer_id TEXT,
                    phrase_hash TEXT,
                    phrase_text TEXT,
                    position INTEGER,
                    outcome TEXT DEFAULT 'PENDING',
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            conn.close()
            print("[Correlation] DB initialized", file=sys.stderr)
        except Exception as e:
            print(f"[Correlation] DB init error: {e}", file=sys.stderr)
    
    def _hash_phrase(self, phrase: str) -> str:
        """Create consistent hash for a phrase."""
        normalized = phrase.lower().strip()
        return hashlib.md5(normalized.encode()).hexdigest()[:12]
    
    def capture_pre_transfer_context(self, transfer_id: str, session_id: str, 
                                      agent_phrases: list) -> bool:
        """
        Capture agent phrases said before a transfer.
        Called when a transfer is registered.
        
        Args:
            transfer_id: The call_id from transfer_log
            session_id: Current session ID
            agent_phrases: List of recent agent phrases (strings)
        
        Returns:
            True if successful
        """
        try:
            # Take last N phrases
            recent = agent_phrases[-self.context_window:] if len(agent_phrases) > self.context_window else agent_phrases
            
            conn = self._get_conn()
            c = conn.cursor()
            
            # Update transfer_log with phrase context
            c.execute("""
                UPDATE transfer_log 
                SET agent_phrases = ?, session_id = ?
                WHERE call_id = ?
            """, (json.dumps(recent), session_id, transfer_id))
            
            # Link each phrase to this transfer
            for pos, phrase in enumerate(recent):
                phrase_hash = self._hash_phrase(phrase)
                c.execute("""
                    INSERT INTO phrase_transfer_link 
                    (transfer_id, phrase_hash, phrase_text, position)
                    VALUES (?, ?, ?, ?)
                """, (transfer_id, phrase_hash, phrase, pos))
            
            conn.commit()
            conn.close()
            
            print(f"[Correlation] Captured {len(recent)} phrases for transfer {transfer_id}", file=sys.stderr)
            return True
            
        except Exception as e:
            print(f"[Correlation] Capture error: {e}", file=sys.stderr)
            return False
    
    def update_outcome(self, transfer_id: str, outcome: str) -> bool:
        """
        Update the outcome of a transfer and recalculate phrase stats.
        
        Args:
            transfer_id: The call_id from transfer_log
            outcome: "SALE", "NO_SALE", or "PENDING"
        
        Returns:
            True if successful
        """
        try:
            outcome = outcome.upper()
            conn = self._get_conn()
            c = conn.cursor()
            
            # Update transfer_log
            c.execute("UPDATE transfer_log SET outcome = ? WHERE call_id = ?", (outcome, transfer_id))
            
            # Update phrase_transfer_link
            c.execute("UPDATE phrase_transfer_link SET outcome = ? WHERE transfer_id = ?", (outcome, transfer_id))
            
            # Get phrases linked to this transfer
            c.execute("SELECT phrase_hash, phrase_text FROM phrase_transfer_link WHERE transfer_id = ?", (transfer_id,))
            phrases = c.fetchall()
            
            # Update phrase_conversion_stats for each phrase
            for phrase_hash, phrase_text in phrases:
                # Check if phrase exists in stats
                c.execute("SELECT times_used, times_converted FROM phrase_conversion_stats WHERE phrase_hash = ?", (phrase_hash,))
                row = c.fetchone()
                
                if not row:
                    # New phrase
                    times_used = 1
                    times_converted = 1 if outcome == "SALE" else 0
                    conversion_rate = times_converted / times_used
                    c.execute("""
                        INSERT INTO phrase_conversion_stats 
                        (phrase_hash, phrase_text, times_used, times_converted, conversion_rate, last_updated)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (phrase_hash, phrase_text, times_used, times_converted, conversion_rate, datetime.datetime.now().isoformat()))
                else:
                    # Update existing
                    times_used = row[0] + 1
                    times_converted = row[1] + (1 if outcome == "SALE" else 0)
                    conversion_rate = times_converted / times_used
                    c.execute("""
                        UPDATE phrase_conversion_stats 
                        SET times_used = ?, times_converted = ?, conversion_rate = ?, last_updated = ?
                        WHERE phrase_hash = ?
                    """, (times_used, times_converted, conversion_rate, datetime.datetime.now().isoformat(), phrase_hash))
            
            conn.commit()
            conn.close()
            
            print(f"[Correlation] Updated outcome {outcome} for transfer {transfer_id}, updated {len(phrases)} phrases", file=sys.stderr)
            return True
            
        except Exception as e:
            print(f"[Correlation] Outcome update error: {e}", file=sys.stderr)
            return False
    
    def get_phrase_effectiveness(self, min_uses: int = 2, limit: int = 20) -> list:
        """
        Get phrases ranked by conversion rate.
        
        Args:
            min_uses: Minimum times a phrase was used to be included
            limit: Max results to return
        
        Returns:
            List of dicts with phrase stats
        """
        try:
            conn = self._get_conn()
            c = conn.cursor()
            
            c.execute("""
                SELECT phrase_text, times_used, times_converted, conversion_rate
                FROM phrase_conversion_stats
                WHERE times_used >= ?
                ORDER BY conversion_rate DESC, times_used DESC
                LIMIT ?
            """, (min_uses, limit))
            
            results = []
            for row in c.fetchall():
                results.append({
                    "phrase": row[0],
                    "times_used": row[1],
                    "times_converted": row[2],
                    "conversion_rate": row[3],
                    "conversion_pct": f"{row[3]*100:.1f}%"
                })
            
            conn.close()
            return results
            
        except Exception as e:
            print(f"[Correlation] Get effectiveness error: {e}", file=sys.stderr)
            return []
    
    def get_pending_transfers(self, limit: int = 20) -> list:
        """Get transfers pending outcome update."""
        try:
            conn = self._get_conn()
            c = conn.cursor()
            
            c.execute("""
                SELECT call_id, timestamp, disposition, agent_phrases
                FROM transfer_log 
                WHERE outcome = 'PENDING'
                ORDER BY timestamp DESC
                LIMIT ?
            """, (limit,))
            
            results = []
            for row in c.fetchall():
                results.append({
                    "call_id": row[0],
                    "timestamp": row[1],
                    "disposition": row[2],
                    "phrases": json.loads(row[3]) if row[3] else []
                })
            
            conn.close()
            return results
            
        except Exception as e:
            print(f"[Correlation] Get pending error: {e}", file=sys.stderr)
            return []
    
    def generate_insights_report(self) -> dict:
        """Generate a full insights report."""
        try:
            conn = self._get_conn()
            c = conn.cursor()
            
            # Total stats
            c.execute("SELECT COUNT(*) FROM transfer_log WHERE outcome != 'PENDING'")
            total_resolved = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM transfer_log WHERE outcome = 'SALE'")
            total_sales = c.fetchone()[0]
            
            c.execute("SELECT COUNT(*) FROM transfer_log WHERE outcome = 'PENDING'")
            total_pending = c.fetchone()[0]
            
            # Top phrases
            top_phrases = self.get_phrase_effectiveness(min_uses=2, limit=10)
            
            conn.close()
            
            overall_rate = total_sales / total_resolved if total_resolved > 0 else 0
            
            return {
                "total_transfers_resolved": total_resolved,
                "total_sales": total_sales,
                "total_pending": total_pending,
                "overall_conversion_rate": overall_rate,
                "overall_conversion_pct": f"{overall_rate*100:.1f}%",
                "top_phrases": top_phrases
            }
            
        except Exception as e:
            print(f"[Correlation] Report error: {e}", file=sys.stderr)
            return {}
    
    def print_report(self):
        """Print human-readable report."""
        report = self.generate_insights_report()
        
        print("\n" + "="*60, file=sys.stderr)
        print("📊 TRANSFER-TO-SALE CORRELATION REPORT", file=sys.stderr)
        print("="*60, file=sys.stderr)
        print(f"Total Transfers Resolved: {report.get('total_transfers_resolved', 0)}", file=sys.stderr)
        print(f"Total Sales: {report.get('total_sales', 0)}", file=sys.stderr)
        print(f"Pending Outcomes: {report.get('total_pending', 0)}", file=sys.stderr)
        print(f"Overall Conversion Rate: {report.get('overall_conversion_pct', '0%')}", file=sys.stderr)
        print("-"*60, file=sys.stderr)
        
        top_phrases = report.get('top_phrases', [])
        if top_phrases:
            print("\n🏆 Top Converting Phrases:", file=sys.stderr)
            for i, p in enumerate(top_phrases[:5], 1):
                phrase = p['phrase'][:50] + "..." if len(p['phrase']) > 50 else p['phrase']
                print(f"   {i}. \"{phrase}\" ({p['conversion_pct']}, {p['times_used']}×)", file=sys.stderr)
        else:
            print("\n⚠️ Not enough data yet. Mark some transfer outcomes first.", file=sys.stderr)
        
        print("\n" + "="*60, file=sys.stderr)


# CLI Entry Point
if __name__ == "__main__":
    engine = TransferCorrelationEngine()
    engine.print_report()
