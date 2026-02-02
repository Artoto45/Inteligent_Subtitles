import uuid
import datetime
import database

class SessionManager:
    def __init__(self):
        self.current_session_id = None
        self.session_start_time = None
        self.phrase_count = 0
        
        # Phase 19: Learning State
        self.last_client_sentiment = "neutral"
        self.last_phase = "INTRO"
        self.last_rebuttal_id = None
        self.last_rebuttal_ts = None
        
        database.init_db()
        from src.ai import stats_db # Import lazy to avoid circles
        self.stats_db = stats_db

    def start_new_session(self, custom_id=None):
        """Genera un ID único para la llamada y prepara la DB."""
        if self.current_session_id:
            self.end_current_session()

        if custom_id:
            self.current_session_id = custom_id
        else:
            now = datetime.datetime.now()
            short_code = str(uuid.uuid4())[:4].upper()
            self.current_session_id = f"{now.strftime('%Y%m%d-%H%M')}-{short_code}"
        
        self.session_start_time = datetime.datetime.now()
        self.phrase_count = 0
        
        # Reset Learning State
        self.last_client_sentiment = "neutral"
        self.last_phase = "INTRO"
        self.last_rebuttal_id = None
        self.last_rebuttal_ts = None
        
        database.create_session(self.current_session_id)
        return self.current_session_id

    def end_current_session(self):
        """Finaliza formalmente la sesión actual."""
        if self.current_session_id:
            database.end_session(self.current_session_id)
            self.current_session_id = None
            self.session_start_time = None

    def is_active(self):
        """Devuelve True si hay una sesión activa."""
        return self.current_session_id is not None

    def determine_phase(self, text):
        """
        Intuición de Proceso: Determina en qué fase de la venta estamos.
        Basado en tiempo y palabras clave simples.
        """
        if not self.session_start_time: return "Unknown"
        
        elapsed = (datetime.datetime.now() - self.session_start_time).seconds
        text_lower = text.lower()
        
        # Lógica heurística
        if elapsed < 45:
            return "INTRO"
        elif "precio" in text_lower or "costo" in text_lower or "dólares" in text_lower:
            return "NEGOCIACION"
        elif "tarjeta" in text_lower or "acuerdo" in text_lower or "firma" in text_lower:
            return "CIERRE"
        elif elapsed > 600: # 10 minutos
            return "PROFUNDIZACION"
        else:
            return "DESARROLLO"

    def _get_sentiment_score(self, sentiment):
        if sentiment == "positive": return 1
        if sentiment == "negative": return -1
        return 0

    def _get_phase_score(self, phase):
        order = ["Unknown", "INTRO", "DESARROLLO", "PROFUNDIZACION", "NEGOCIACION", "CIERRE"]
        try:
            return order.index(phase)
        except ValueError:
            return 0

    def save_transcription(self, text, confidence=1.0, speaker='client', 
                           sentiment=None, suggestion=None, suggestion_id=None,
                           category=None, source=None, matched_pattern=None):
        """Método fachada para guardar datos sin exponer SQL."""
        if self.current_session_id:
            if not text: return
            
            # Calcular fase
            phase = self.determine_phase(text)
            self.phrase_count += 1
            
            # --- Phase 19: Implicit Learning Logic ---
            if speaker == "client":
                now = datetime.datetime.now()
                
                # A) Evaluar impacto del rebuttal anterior (si hubo uno hace < 30 seg)
                if self.last_rebuttal_id and self.last_rebuttal_ts:
                    time_since_rebuttal = (now - self.last_rebuttal_ts).seconds
                    
                    if time_since_rebuttal < 30:
                        vote = 0
                        
                        # 1. Sentiment Delta
                        prev_score = self._get_sentiment_score(self.last_client_sentiment)
                        curr_score = self._get_sentiment_score(sentiment)
                        
                        if curr_score > prev_score:
                            vote += 1 # Improved sentiment
                        elif curr_score < prev_score:
                            vote -= 1 # Worsened sentiment
                            
                        # 2. Phase Delta
                        prev_phase_idx = self._get_phase_score(self.last_phase)
                        curr_phase_idx = self._get_phase_score(phase)
                        
                        if curr_phase_idx > prev_phase_idx:
                            vote += 1 # Advanced phase
                            
                        # Log feedback if significant
                        if vote != 0 and self.stats_db:
                            print(f"[Learning] Rebuttal '{self.last_rebuttal_id}' got Vote: {vote} (Sent:{self.last_client_sentiment}->{sentiment}, Phase:{self.last_phase}->{phase})")
                            self.stats_db.log_feedback(self.current_session_id, self.last_rebuttal_id, 1 if vote > 0 else -1)
                            # Reset to avoid double voting for same rebuttal
                            self.last_rebuttal_id = None 

                # Update State
                self.last_client_sentiment = sentiment or "neutral"
                self.last_phase = phase
            
            # Si se generó NUEVO rebuttal en este turno, marcarlo para evaluación futura
            if suggestion_id:
                self.last_rebuttal_id = suggestion_id
                self.last_rebuttal_ts = datetime.datetime.now()
            
            # Enviar a DB
            database.insert_transcript(
                self.current_session_id, 
                text, 
                confidence,
                phase=phase,
                speaker=speaker,
                sentiment=sentiment,
                suggestion=suggestion,
                suggestion_id=suggestion_id,
                category=category,
                source=source,
                matched_pattern=matched_pattern
            )

    def get_summary_stats(self):
        if self.current_session_id:
            return database.get_session_stats(self.current_session_id)
        return {}
