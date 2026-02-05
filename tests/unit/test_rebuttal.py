import pytest
import os
from unittest.mock import MagicMock

def test_explicit_regex_match(rebuttal_engine):
    """Testea que el matching por regex funcione."""
    # "hola" está en los patterns de test_greeting
    result = rebuttal_engine.process("Hola, buenas tardes")
    
    assert result is not None
    assert result["id"] == "test_greeting"
    assert result["matched_pattern"] == "hola"
    assert result["source"] == "explicit"

def test_deduplication(rebuttal_engine):
    """Testea que no se sugiera la misma regla dos veces."""
    # Primera vez
    res1 = rebuttal_engine.process("Hola")
    assert res1 is not None
    assert res1["id"] == "test_greeting"
    
    # Segunda vez (debería ser ignorada)
    res2 = rebuttal_engine.process("Hola de nuevo")
    assert res2 is None
    
    # Reset context
    rebuttal_engine.reset_context()
    
    # Debería funcionar de nuevo
    res3 = rebuttal_engine.process("Hola")
    assert res3 is not None
    assert res3["id"] == "test_greeting"

def test_no_match(rebuttal_engine):
    """Testea texto que no debería hacer match."""
    result = rebuttal_engine.process("Texto random sin sentido")
    assert result is None

def test_hot_reload_check(rebuttal_engine, tmp_path):
    """Verifica que el sistema detecta cambios en el archivo de reglas."""
    # Accedemos a la ruta del archivo temporal creado en el fixture
    rules_path = rebuttal_engine.rules_path
    
    # Forzamos un last_mtime antiguo para simular que ya se leyó
    import time
    rebuttal_engine.last_rules_mtime = time.time() - 100
    
    # Modificamos el archivo
    new_rules = [{"id": "new_rule", "patterns": ["nuevo"], "rebuttal": "ok"}]
    import json
    with open(rules_path, "w") as f:
        json.dump(new_rules, f)
        
    # Cambiamos mtime para asegurar que es más reciente
    os.utime(rules_path, (time.time(), time.time()))
    
    # Al procesar, debería recargar
    rebuttal_engine._check_hot_reload()
    
    # Verificamos que ahora tiene la nueva regla
    assert len(rebuttal_engine.rules) == 1
    assert rebuttal_engine.rules[0]["id"] == "new_rule"
