import pytest
import shutil
import tempfile
import os
import sys

# Ajustar path para importar módulos src
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

import database
from src.ai.rebuttal_engine import RebuttalEngine
from src.ai.sentiment import LocalSentiment
from src.ai.semantic_engine import SemanticEngine

@pytest.fixture
def mock_db():
    """Fixture para usar una base de datos temporal en tests."""
    # Crear archivo temporal
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_intel_subs.db")
    
    # Redirigir la base de datos global
    original_db_file = database.DB_FILE
    database.DB_FILE = db_path
    database.init_db()
    
    yield database
    
    # Teardown
    database.DB_FILE = original_db_file
    
    # En Windows, sqlite puede mantener el lock un poco más de lo esperado
    import gc
    import time
    conn = None
    c = None
    gc.collect()
    
    retries = 3
    for i in range(retries):
        try:
            shutil.rmtree(temp_dir)
            break
        except PermissionError:
            time.sleep(0.1)
    else:
        # Si falla después de retries, ignorar (se limpia luego por OS)
        pass

@pytest.fixture
def mock_rebuttal_rules():
    """Retorna un set de reglas de ejemplo."""
    return [
        {
            "id": "test_greeting",
            "category": "opening",
            "patterns": ["hola", "buenos dias"],
            "rebuttal": "Hola, ¿cómo estás?",
            "semantic_anchor": "saludo inicial cortes"
        },
        {
            "id": "test_price",
            "category": "objection",
            "patterns": ["muy caro", "costoso"],
            "variaitons": [
                 {"id": "v1", "text": "Entiendo, pero vale la pena."},
                 {"id": "v2", "text": "Es una inversión."}
            ],
            "rebuttal": "El precio refleja la calidad.",
            "semantic_anchor": "el cliente se queja del precio alto"
        }
    ]

@pytest.fixture
def rebuttal_engine(mock_rebuttal_rules, tmp_path):
    """Instancia RebuttalEngine con reglas mockeadas."""
    # Crear archivo de reglas temporal
    rules_file = tmp_path / "test_rules.json"
    import json
    with open(rules_file, "w", encoding="utf-8") as f:
        json.dump(mock_rebuttal_rules, f)
        
    engine = RebuttalEngine(rules_path=str(rules_file))
    return engine

@pytest.fixture
def sentiment_analyzer():
    return LocalSentiment()

@pytest.fixture
def semantic_engine():
    return SemanticEngine()
