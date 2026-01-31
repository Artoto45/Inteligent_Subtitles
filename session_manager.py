import uuid
import datetime
import database

class SessionManager:
    def __init__(self):
        self.current_session_id = None
        self.session_start_time = None
        self.phrase_count = 0
        database.init_db()

    def start_new_session(self, custom_id=None):
        """Genera un ID único para la llamada y prepara la DB."""
        # Si había una anterior, cerrarla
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
        
        database.create_session(self.current_session_id)
        return self.current_session_id

    def end_current_session(self):
        """Finaliza formalmente la sesión actual."""
        if self.current_session_id:
            database.end_session(self.current_session_id)
            self.current_session_id = None
            self.session_start_time = None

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

    def save_transcription(self, text, confidence=1.0):
        """Método fachada para guardar datos sin exponer SQL."""
        if self.current_session_id:
            if not text: return
            
            # Calcular fase
            phase = self.determine_phase(text)
            self.phrase_count += 1
            
            # Enviar a DB
            database.insert_transcript(
                self.current_session_id, 
                text, 
                confidence,
                phase=phase
            )

    def get_summary_stats(self):
        if self.current_session_id:
            return database.get_session_stats(self.current_session_id)
        return {}
