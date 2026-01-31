import sqlite3
import datetime
import os
import sys

DB_NAME = "intel_subs.db"

def get_connection():
    """Establece conexión con la base de datos."""
    return sqlite3.connect(DB_NAME)

def init_db():
    """Inicializa la estructura de tablas si no existen."""
    try:
        conn = get_connection()
        c = conn.cursor()
        
        # Tabla de Sesiones (Llamadas)
        c.execute('''
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                start_time DATETIME DEFAULT CURRENT_TIMESTAMP,
                end_time DATETIME,
                avg_confidence REAL,
                total_kewords INTEGER DEFAULT 0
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
                FOREIGN KEY(session_id) REFERENCES sessions(session_id)
            )
        ''')
        
        # Migración simple: Intentar añadir columna 'phase' si no existe (para versiones previas)
        try:
            c.execute("ALTER TABLE transcripts ADD COLUMN phase TEXT")
        except sqlite3.OperationalError:
            pass # Ya existe
        
        conn.commit()
        conn.close()
        # print("[DB] Base de datos inicializada correctamente.", file=sys.stderr)
    except Exception as e:
        print(f"[DB] Error inicializando base de datos: {e}", file=sys.stderr)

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
        print(f"[DB] Error creando sesión: {e}", file=sys.stderr)

def end_session(session_id):
    """Marca el fin de una sesión."""
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute("UPDATE sessions SET end_time = CURRENT_TIMESTAMP WHERE session_id = ?", (session_id,))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error cerrando sesión: {e}", file=sys.stderr)

def insert_transcript(session_id, text, confidence, duration_ms=0, phase="Unknown"):
    """Guarda un fragmento de texto en la historia."""
    try:
        conn = get_connection()
        c = conn.cursor()
        c.execute('''
            INSERT INTO transcripts (session_id, text, confidence, duration_ms, phase)
            VALUES (?, ?, ?, ?, ?)
        ''', (session_id, text, confidence, duration_ms, phase))
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[DB] Error guardando transcripción: {e}", file=sys.stderr)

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
