import datetime
import sqlite3
import os
import sys

# Cost Constants
COST_DEEPGRAM_PER_MIN = 0.0086 # $0.0043 x 2 streams (approx)
COST_EMBEDDING_PER_1K = 0.00002

# Revenue Constants
REV_TRANSFER_EN = 0.50
REV_TRANSFER_ES = 0.25
REV_SALE = 5.00

# Goals
GOAL_LV = 20
GOAL_SAT = 10

DB_FILE = "intel_subs.db"

class NetProfitEngine:
    def __init__(self):
        self._init_db()
        # In-memory accumulator for current session/day (simplified)
        self.usage_audio_min = 0.0
        self.usage_embedding_tok = 0
        
    def _get_conn(self):
        return sqlite3.connect(DB_FILE, check_same_thread=False)

    def _init_db(self):
        try:
            conn = self._get_conn()
            c = conn.cursor()
            c.execute('''
                CREATE TABLE IF NOT EXISTS daily_economics (
                    date TEXT PRIMARY KEY,
                    count_en INTEGER DEFAULT 0,
                    count_es INTEGER DEFAULT 0,
                    count_sales INTEGER DEFAULT 0,
                    cost_audio REAL DEFAULT 0.0,
                    cost_ai REAL DEFAULT 0.0,
                    last_updated DATETIME
                )
            ''')
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[Economics] DB Init Error: {e}", file=sys.stderr)

    def _get_today_str(self):
        return datetime.date.today().isoformat()

    def get_daily_metrics(self):
        """Fetch current day metrics from DB."""
        today = self._get_today_str()
        conn = self._get_conn()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM daily_economics WHERE date = ?", (today,))
        row = cursor.fetchone()
        conn.close()
        
        if not row:
            return {
                "en": 0, "es": 0, "sales": 0, 
                "cost_audio": 0.0, "cost_ai": 0.0
            }
        
        return {
            "en": row[1], "es": row[2], "sales": row[3],
            "cost_audio": row[4], "cost_ai": row[5]
        }

    def log_event(self, event_type: str):
        """Log revenue events: 'transfer_en', 'transfer_es', 'sale'"""
        today = self._get_today_str()
        col_map = {
            "transfer_en": "count_en",
            "transfer_es": "count_es",
            "sale": "count_sales"
        }
        
        col = col_map.get(event_type)
        if not col: return

        conn = self._get_conn()
        c = conn.cursor()
        # Upsert logic
        c.execute(f"""
            INSERT INTO daily_economics (date, {col}, last_updated) 
            VALUES (?, 1, CURRENT_TIMESTAMP)
            ON CONFLICT(date) DO UPDATE SET 
                {col} = {col} + 1,
                last_updated = CURRENT_TIMESTAMP
        """, (today,))
        conn.commit()
        conn.close()

    def log_cost(self, audio_seconds=0, tokens=0):
        """Log operational costs."""
        if audio_seconds <= 0 and tokens <= 0: return
        
        today = self._get_today_str()
        cost_a = (audio_seconds / 60.0) * COST_DEEPGRAM_PER_MIN
        cost_t = (tokens / 1000.0) * COST_EMBEDDING_PER_1K
        
        conn = self._get_conn()
        c = conn.cursor()
        c.execute("""
            INSERT INTO daily_economics (date, cost_audio, cost_ai, last_updated)
            VALUES (?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(date) DO UPDATE SET
                cost_audio = cost_audio + ?,
                cost_ai = cost_ai + ?,
                last_updated = CURRENT_TIMESTAMP
        """, (today, cost_a, cost_t, cost_a, cost_t))
        conn.commit()
        conn.close()

    def calculate_pnl(self):
        """
        Returns full P&L dict:
        {
            "revenue": float,
            "cost": float,
            "net_profit": float,
            "is_unlocked": bool,
            "goal_progress": int,
            "goal_target": int
        }
        """
        metrics = self.get_daily_metrics()
        
        # 1. Determine Rules based on Day
        weekday = datetime.date.today().weekday() # 0=Mon, 6=Sun
        is_saturday = (weekday == 5)
        target = GOAL_SAT if is_saturday else GOAL_LV
        
        # 2. Check Unlock
        count_en = metrics["en"]
        is_unlocked = count_en >= target
        
        # 3. Calculate Revenue
        revenue = 0.0
        if is_unlocked:
            revenue += count_en * REV_TRANSFER_EN
            revenue += metrics["es"] * REV_TRANSFER_ES
            revenue += metrics["sales"] * REV_SALE
            
        # 4. Calculate Costs
        total_cost = metrics["cost_audio"] + metrics["cost_ai"]
        
        return {
            "revenue": revenue,
            "cost": total_cost,
            "net_profit": revenue - total_cost,
            "is_unlocked": is_unlocked,
            "goal_progress": count_en,
            "goal_target": target,
            "metrics": metrics
        }
