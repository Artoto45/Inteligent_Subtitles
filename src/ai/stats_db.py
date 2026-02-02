import sqlite3
import datetime
import os
import sys

# Reutilizamos la misma DB principal para no fragmentar datos
DB_FILE = "intel_subs.db"

def get_connection():
    return sqlite3.connect(DB_FILE, timeout=10.0, check_same_thread=False)

def init_stats_tables():
    """Crea las tablas necesarias para el aprendizaje si no existen."""
    try:
        conn = get_connection()
        c = conn.cursor()
        
        # Tabla de estadísticas acumuladas por Rebuttal
        c.execute('''
            CREATE TABLE IF NOT EXISTS rebuttal_stats (
                rebuttal_id TEXT PRIMARY KEY,
                attempts INTEGER DEFAULT 0,
                success_count INTEGER DEFAULT 0,
                fail_count INTEGER DEFAULT 0,
                score REAL DEFAULT 0.5,
                last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Tabla de logs de feedback individuales (Traza de aprendizaje)
        c.execute('''
            CREATE TABLE IF NOT EXISTS feedback_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT,
                rebuttal_id TEXT,
                vote INTEGER, -- 1 = Thumbs Up, -1 = Thumbs Down
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    except Exception as e:
        print(f"[AI-Stats] Error init tables: {e}", file=sys.stderr)

def log_feedback(session_id, rebuttal_id, vote):
    """
    Registra un voto (1 o -1) y actualiza las estadísticas.
    """
    try:
        conn = get_connection()
        c = conn.cursor()
        
        # 1. Log del evento
        c.execute("INSERT INTO feedback_logs (session_id, rebuttal_id, vote) VALUES (?, ?, ?)", 
                  (session_id, rebuttal_id, vote))
        
        # 2. Actualizar estadísticas acumuladas (Upsert simple)
        # Primero verificamos si existe
        c.execute("SELECT attempts, success_count, fail_count FROM rebuttal_stats WHERE rebuttal_id = ?", (rebuttal_id,))
        row = c.fetchone()
        
        if not row:
            attempts = 1
            success = 1 if vote > 0 else 0
            fail = 1 if vote < 0 else 0
            c.execute("INSERT INTO rebuttal_stats (rebuttal_id, attempts, success_count, fail_count) VALUES (?, ?, ?, ?)",
                      (rebuttal_id, attempts, success, fail))
        else:
            # Incremental update
            c.execute("""
                UPDATE rebuttal_stats 
                SET attempts = attempts + 1,
                    success_count = success_count + ?,
                    fail_count = fail_count + ?,
                    last_updated = CURRENT_TIMESTAMP
                WHERE rebuttal_id = ?
            """, (1 if vote > 0 else 0, 1 if vote < 0 else 0, rebuttal_id))
            
        # 3. Recalcular Score simple (Win rate)
        c.execute("""
            UPDATE rebuttal_stats 
            SET score = CAST(success_count AS REAL) / CAST(attempts AS REAL)
            WHERE rebuttal_id = ?
        """, (rebuttal_id,))
        
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        print(f"[AI-Stats] Error logging feedback: {e}", file=sys.stderr)
        return False

import random

def get_top_rebuttal(variations):
    """
    Selecciona la mejor variación usando estrategia Epsilon-Greedy (Exploración vs Explotación).
    variations: lista de dicts [{'id': 'v1', 'text': '...'}, ...]
    """
    if not variations:
        return None
    
    # 1. Exploración (10% de las veces o si es lista nueva)
    epsilon = 0.2 # 20% de probabilidad de probar algo aleatorio para seguir aprendiendo
    if random.random() < epsilon:
        return random.choice(variations)

    try:
        conn = get_connection()
        c = conn.cursor()
        
        best_var = None
        best_score = -1.0
        
        for var in variations:
            vid = var['id']
            # Obtener score
            c.execute("SELECT score, attempts FROM rebuttal_stats WHERE rebuttal_id = ?", (vid,))
            row = c.fetchone()
            
            score = 0.5 # Default neutral
            if row:
                score = row[0]
                # Penalizar levemente si tiene muy pocos intentos (para no confiar ciegamente en 1 success)
                if row[1] < 3: score = 0.5 
            
            if score > best_score:
                best_score = score
                best_var = var
        
        conn.close()
        
        # Si todos son nuevos o iguales, fallback a random
        return best_var if best_var else random.choice(variations)

    except Exception as e:
        print(f"[AI-Stats] Error selecting best rebuttal: {e}", file=sys.stderr)
        return random.choice(variations)
