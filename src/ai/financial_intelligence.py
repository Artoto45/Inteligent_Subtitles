import datetime
from .economics import NetProfitEngine

class FinancialBrain:
    def __init__(self, profit_engine: NetProfitEngine):
        self.engine = profit_engine
        # Config: 8 hour shift default
        self.WORK_HOURS_PER_DAY = 8.0
        self.DAYS_PER_MONTH = 22
        
    def get_elapsed_hours(self, start_hour=9):
        """Calculates hours passed since shift start (default 9 AM)."""
        now = datetime.datetime.now()
        start = now.replace(hour=start_hour, minute=0, second=0, microsecond=0)
        if now < start:
            return 0.01 # Avoid div by zero, shift hasn't started or is pre-shift
        
        diff = (now - start).total_seconds() / 3600.0
        return max(0.01, diff)

    def analyze(self):
        """
        Returns comprehensive Financial Report (FIL Blueprint).
        """
        pnl = self.engine.calculate_pnl()
        net_profit = pnl["net_profit"]
        total_cost = pnl["cost"]
        revenue = pnl["revenue"]
        
        elapsed = self.get_elapsed_hours()
        
        # 1. Profit Per Hour (PPH)
        pph = net_profit / elapsed
        
        # 2. Break Even Metrics
        # How many units needed to cover cost
        bet = total_cost / 0.50 if total_cost > 0 else 0 # Transfers EN
        bes = total_cost / 5.00 if total_cost > 0 else 0 # Sales
        
        # 3. Efficiency
        # Cost Per Minute (assuming elapsed is work time)
        cpm = total_cost / (elapsed * 60) if elapsed > 0 else 0
        
        # 4. Projections (DPP)
        # Simple linear extrapolation
        dpp = pph * self.WORK_HOURS_PER_DAY
        
        # Monthly Projection (MPP)
        mpp = dpp * self.DAYS_PER_MONTH
        
        # 5. OAM Alert Logic
        alerts = []
        if pph < 0:
            alerts.append({"level": "critical", "msg": "📉 Negative Profit Flow! Reduce Costs."})
        elif pph < 2.0:
            alerts.append({"level": "warning", "msg": "⚠️ Low Efficiency (< $2/h)."})
            
        if not pnl["is_unlocked"] and elapsed > 4:
            alerts.append({"level": "warning", "msg": "⏳ Risk of Commission Lock (Mid-day)."})

        return {
            "pnl": pnl,
            "kpis": {
                "pph": pph,
                "bet": bet,
                "bes": bes,
                "cpm": cpm,
                "margin_pct": (net_profit / revenue * 100) if revenue > 0 else 0
            },
            "projections": {
                "daily_end": dpp,
                "monthly": mpp
            },
            "alerts": alerts,
            "meta": {
                "elapsed_hours": elapsed,
                "shift_progress": min(1.0, elapsed / self.WORK_HOURS_PER_DAY)
            }
        }
