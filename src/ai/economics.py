import datetime
import sqlite3
import os
import sys

# Centralized DB path from main database module
import database

# Cost Constants
COST_DEEPGRAM_PER_MIN = 0.0086      # $0.0043 x 2 streams (approx)
COST_DEEPGRAM_SENTIMENT = 0.0010    # $0.0005/min x 2 streams (sentiment feature)
COST_EMBEDDING_PER_1K = 0.00002

# Revenue Constants
REV_HOURLY_RATE = 4.00  # v12.3: User's hourly connection rate
REV_TRANSFER_EN = 0.50  # Bonus per English transfer
REV_TRANSFER_ES = 0.25  # Bonus per Spanish transfer
REV_SALE = 5.00

# Goals
GOAL_LV = 20
GOAL_SAT = 10

class NetProfitEngine:
    def __init__(self):
        self._init_db()
        # In-memory accumulator for current session/day (simplified)
        self.usage_audio_min = 0.0
        self.usage_embedding_tok = 0
        
    def _get_conn(self):
        return sqlite3.connect(database.get_db_file(), check_same_thread=False)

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

    def log_cost(self, audio_seconds=0, tokens=0, sentiment_enabled=True):
        """Log operational costs. sentiment_enabled adds Deepgram sentiment feature cost."""
        if audio_seconds <= 0 and tokens <= 0: return
        
        today = self._get_today_str()
        # Base transcription cost
        cost_a = (audio_seconds / 60.0) * COST_DEEPGRAM_PER_MIN
        # Add sentiment feature cost if enabled
        if sentiment_enabled:
            cost_a += (audio_seconds / 60.0) * COST_DEEPGRAM_SENTIMENT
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
        Returns full P&L dict with hourly-based revenue model.
        """
        metrics = self.get_daily_metrics()
        
        # 1. Determine Rules based on Day
        weekday = datetime.date.today().weekday() # 0=Mon, 6=Sun
        is_saturday = (weekday == 5)
        target = GOAL_SAT if is_saturday else GOAL_LV
        
        # 2. Check Unlock (for bonus transfers)
        count_en = metrics["en"]
        is_unlocked = count_en >= target
        
        # 3. Calculate Elapsed Hours (shift start assumed at 9 AM local)
        now = datetime.datetime.now()
        shift_start = now.replace(hour=9, minute=0, second=0, microsecond=0)
        if now < shift_start:
            elapsed_hours = 0.0
        else:
            elapsed_hours = min(8.0, (now - shift_start).total_seconds() / 3600)
        
        # 4. Calculate Revenue (Hourly + Bonuses)
        # Base revenue: $4/hr for connection time
        base_revenue = elapsed_hours * REV_HOURLY_RATE
        
        # Bonus revenue: Transfer bonuses (only if unlocked)
        bonus_revenue = 0.0
        if is_unlocked:
            bonus_revenue += count_en * REV_TRANSFER_EN
            bonus_revenue += metrics["es"] * REV_TRANSFER_ES
            bonus_revenue += metrics["sales"] * REV_SALE
        
        total_revenue = base_revenue + bonus_revenue
            
        # 5. Calculate Costs (Deepgram + AI)
        cost_deepgram = metrics["cost_audio"]
        cost_ai = metrics["cost_ai"]
        total_cost = cost_deepgram + cost_ai
        
        return {
            "revenue": total_revenue,
            "base_revenue": base_revenue,
            "bonus_revenue": bonus_revenue,
            "cost": total_cost,
            "cost_deepgram": cost_deepgram,
            "cost_ai": cost_ai,
            "net_profit": total_revenue - total_cost,
            "is_unlocked": is_unlocked,
            "goal_progress": count_en,
            "goal_target": target,
            "elapsed_hours": elapsed_hours,
            "metrics": metrics
        }
