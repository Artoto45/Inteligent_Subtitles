from datetime import datetime, time, timedelta

class PayrollCalculator:
    def __init__(self):
        # Tarifas
        self.HOURLY_RATE = 4.00
        self.TRANSFER_ES_RATE = 0.25
        self.TRANSFER_EN_RATE = 0.50
        self.SALE_COMMISSION = 5.00
        
        # Costos Operativos
        # Deepgram Nova-3 Ratio (Based on 31 Jan Report: $1.08 / 144min = $0.0075 Total)
        # Adjusted to 0.0040 per stream to match Total ~0.0080
        self.DEEPGRAM_RATE_PER_MIN = 0.0040 
        self.ACTIVE_STREAMS = 2 # Client + Agent
        
        # Reglas / Metas
        self.GOAL_TRANSFERS_EN_FOR_BONUS = 20 # Desbloquea comisiones por transferencia
        self.GOAL_TRANSFERS_EN_FOR_SALE = 15  # Desbloquea comisiones por venta
        
    def calculate_shift_hours(self, start_time: datetime, end_time: datetime = None):
        """Calcula horas pagas basado en horario (descontando Lunch)."""
        if not end_time:
            end_time = datetime.now()
            
        total_duration = (end_time - start_time).total_seconds() / 3600.0
        
        # Descuento de Lunch (1 hora) si la jornada cruza las 3-4 PM
        # Simplificación: si trabaja más de 5 horas un lunes-viernes, descontamos 1h
        is_weekend = start_time.weekday() >= 5 # 5=Sat, 6=Sun
        
        paid_hours = total_duration
        
        if not is_weekend:
            # Si trabajó durante la hra de almuerzo (aprox)
            # Regla simple: Si la sesión duró más de 6 horas, restamos 1 de lunch
            if total_duration > 6.0:
                paid_hours -= 1.0
                
        return max(0.0, paid_hours)

        return max(0.0, paid_hours)

    def calculate_daily_earnings(self, hours_worked, transfers_en, transfers_es, sales, actual_usage_minutes=0):
        """
        Calcula ganancia del día aplicando las reglas de desbloqueo.
        usage_minutes: Minutos reales de uso de la app (para costos)
        """
        # 1. Pago Base (Horas) - Siempre aplica
        base_pay = hours_worked * self.HOURLY_RATE
        
        # 2. Bonos (Condicionales)
        commission_pay = 0.0
        
        # Regla 1: Comisiones por Transferencia (Solo si EN >= 20)
        if transfers_en >= self.GOAL_TRANSFERS_EN_FOR_BONUS:
            commission_pay += (transfers_en * self.TRANSFER_EN_RATE)
            commission_pay += (transfers_es * self.TRANSFER_ES_RATE)
            
        # Regla 2: Comisiones por Venta (Solo si EN >= 15)
        if transfers_en >= self.GOAL_TRANSFERS_EN_FOR_SALE:
            commission_pay += (sales * self.SALE_COMMISSION)
            
        # 3. Costos (Deepgram)
        # Usamos los minutos REALES de sesión, nolo el tiempo de turno
        # El costo es: Minutos * Precio * 2 (Cliente + Agente)
        deepgram_cost = actual_usage_minutes * self.DEEPGRAM_RATE_PER_MIN * self.ACTIVE_STREAMS
        
        gross_total = base_pay + commission_pay
        net_total = gross_total - deepgram_cost
            
        return {
            "total": max(0.0, net_total), # No podemos ganar negativo (o sí? dejemos 0 por salud mental)
            "gross_total": gross_total,
            "base": base_pay,
            "commissions": commission_pay,
            "costs": deepgram_cost,
            "locked_transfer_bonus": (transfers_en < self.GOAL_TRANSFERS_EN_FOR_BONUS),
            "locked_sale_bonus": (transfers_en < self.GOAL_TRANSFERS_EN_FOR_SALE)
        }
