import sqlite3
import datetime
import os
import sys
import json
from src.utils.logging_config import setup_logging
from src.utils.retry import retry_operation

logger = setup_logging("Database")

# Configuración
DB_FILE = "intel_subs.db" # Default Operation

def get_db_file():
    """Returns the current DB file path (for import by other modules)."""
    return DB_FILE

def set_db_mode(mode):
    """Cambia el archivo de DB según el modo (test/operation)."""
    global DB_FILE
    if mode == "test":
        DB_FILE = "intel_subs_test.db"
    else:
        DB_FILE = "intel_subs.db"
    logger.info(f"Modo: {mode.upper()} -> {DB_FILE}")

def get_connection():
    """Establece conexión con la base de datos."""
    # Timeout aumentado para soportar concurrencia (monitor + 2 streams + dashboard)
    return sqlite3.connect(DB_FILE, timeout=30.0, check_same_thread=False)

def init_db():
    """Inicializa la estructura de tablas si no existen."""
    try:
        conn = get_connection()
        # Activar WAL Mode para mejor concurrencia (lectura/escritura simultánea)
        conn.execute("PRAGMA journal_mode=WAL;")
        c = conn.cursor()
        
        # Tabla de Sesiones (Llamadas)
        c.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                end_time DATETIME,
                avg_confidence REAL,
                total_kewords INTEGER DEFAULT 0,
                outcome TEXT -- 'transfer_en', 'transfer_es', 'sale', 'none'
            )
        ''')
        
        # Tabla de Transcripciones
        c.execute('''
            CREATE TABLE IF NOT EXISTS transcripts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                text TEXT,
                confidence REAL,
                duration_ms INTEGER,
                phase TEXT,
                speaker TEXT DEFAULT 'client',
                FOREIGN KEY(session_id) REFERENCES sessions(session_id)
            )
        ''')
        
        # Migración simple: Intentar añadir columna 'phase' si no existe
        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN phase TEXT")
        except sqlite3.OperationalError:
            pass 
            
        # Migración Fase 6: Speaker
        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN speaker TEXT DEFAULT 'client'")
        except sqlite3.OperationalError:
            pass
            
        # Migración Fase 7: Outcome (Resultados de llamada)
        try:
            c.execute("ALTER TABLE sessions ADD COLUMN outcome TEXT")
        except sqlite3.OperationalError:
            pass

        # Migración Fase 13: Sentiment & Suggestion
        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN sentiment TEXT")
        except sqlite3.OperationalError:
            pass

        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN suggestion TEXT")
        except sqlite3.OperationalError:
            pass

        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN suggestion_id TEXT")
        except sqlite3.OperationalError:
            pass

        # Migración Fase OAM: Metadata Avanzada de Sugerencias
        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN suggestion_category TEXT")
        except sqlite3.OperationalError:
            pass

        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN suggestion_source TEXT")
        except sqlite3.OperationalError:
            pass

        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN suggestion_pattern TEXT")
        except sqlite3.OperationalError:
            pass

        # Migración v12.5: Historial Completo de Disposiciones
        c.execute('''
            CREATE TABLE IF NOT EXISTS disposition_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                disposition_call_id TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()
        logger.debug("Base de datos inicializada correctamente.")
    except Exception as e:
        logger.error(f"Error inicializando base de datos: {e}")

@retry_operation(exceptions=sqlite3.OperationalError)
def update_session_outcome(session_id, outcome):
    """Actualiza el resultado de negocio de una sesión."""
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("UPDATE sessions SET outcome = ? WHERE session_id = ?", (outcome, session_id))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error actualizando outcome: {e}")

def get_first_activity_today():
    """Devuelve la hora de la primera sesión de hoy (LOCAL) para calcular shift."""
    try:
        conn = get_connection()
        c = conn.cursor()
        # Comparar fechas en hora local para consistencia
        c.execute("SELECT MIN(start_time) FROM sessions WHERE date(start_time, 'localtime') = date('now', 'localtime')")
        result = c.fetchone()[0]
        conn.close()
        
        if result:
            # result es string UTC "YYYY-MM-DD HH:MM:SS"
            dt_utc = datetime.datetime.strptime(result, "%Y-%m-%d %H:%M:%S")
            # Ajuste simple a local (asumiendo sistema configuraos)
            # Hack robusto: Restar timezone offset local
            now = datetime.datetime.now()
            utcnow = datetime.datetime.utcnow()
            offset = now - utcnow
            
            dt_local = dt_utc + offset
            return dt_local.time()
            
        return None
    except Exception as e:
        logger.error(f"Error getting first activity: {e}")
        return None

def get_total_session_duration_today():
    """Calcula la duración total (en minutos) de las sesiones de hoy."""
    try:
        conn = get_connection()
        c = conn.cursor()
        # Sumar diferencia entre end_time y start_time en segundos, luego / 60
        # Solo sesiones cerradas (que tengan end_time)
        query = """
            SELECT SUM((strftime('%s', end_time) - strftime('%s', start_time))) 
            FROM sessions 
            WHERE date(start_time, 'localtime') = date('now', 'localtime')
            AND end_time IS NOT NULL
        """
        c.execute(query)
        result = c.fetchone()[0]
        conn.close()
        
        if result:
            return float(result) / 60.0 # Segundos a Minutos
        return 0.0
    except Exception as e:
        logger.error(f"Error calculating duration: {e}")
        return 0.0

@retry_operation(exceptions=sqlite3.OperationalError)
def create_session(session_id):
    """Registra una nueva sesión en la DB."""
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("INSERT INTO sessions (session_id) VALUES (?)", (session_id,))
        conn.commit()
        conn.close()
    except sqlite3.IntegrityError:
        pass
    except Exception as e:
        logger.error(f"Error creando sesión: {e}")

@retry_operation(exceptions=sqlite3.OperationalError)
def end_session(session_id):
    """Marca el fin de una sesión y guarda estadísticas finales."""
    try:
        conn = get_connection()
        c = conn.cursor()
        
        # 1. Calcular estadísticas antes de cerrar
        c.execute("SELECT AVG(confidence), COUNT(*) FROM transcripts WHERE session_id = ?", (session_id,))
        stats = c.fetchone()
        avg_conf = stats[0] if stats[0] else 0.0
        # total_keywords por ahora lo dejamos en 0 o count de frases
        
        # 2. Actualizar sesión
        c.execute('''
            UPDATE sessions 
            SET end_time = CURRENT_TIMESTAMP,
            avg_confidence = ?
            WHERE session_id = ?
        ''', (avg_conf, session_id))
        
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error cerrando sesión: {e}")

@retry_operation(exceptions=sqlite3.OperationalError)
def insert_transcript(session_id, text, confidence, duration_ms=0, phase="Unknown", speaker="client", 
                      sentiment=None, suggestion=None, suggestion_id=None,
                      category=None, source=None, matched_pattern=None):
    """Guarda un fragmento de texto en la historia."""
    try:
        conn = get_connection()
        c = conn.cursor()
        # Campos opcionales
        c.execute('''
            INSERT INTO transcripts (
                session_id, text, confidence, duration_ms, phase, speaker, 
                sentiment, suggestion, suggestion_id, 
                suggestion_category, suggestion_source, suggestion_pattern
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (session_id, text, confidence, duration_ms, phase, speaker, 
              sentiment, suggestion, suggestion_id,
              category, source, matched_pattern))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error guardando transcripción: {e}")

def get_session_stats(session_id):
    """Recupera estadísticas básicas para el cierre."""
    try:
        conn = get_connection()
        c = conn.cursor()
        # Avg confidence
        c.execute("SELECT AVG(confidence), COUNT(*) FROM transcripts WHERE session_id = ?", (session_id,))
        avg_conf, count = c.fetchone()
        
        conn.close()
        return {
            "avg_confidence": avg_conf if avg_conf else 0.0,
            "total_phrases": count
        }
    except Exception:
        return {}
