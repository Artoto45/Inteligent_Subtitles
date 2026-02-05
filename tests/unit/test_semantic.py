import pytest
from unittest.mock import MagicMock, patch

def test_semantic_match_mocked(semantic_engine):
    """Testea find_match mockeando la llamada a OpenAI."""
    # Mock get_embedding to return fixed vectors
    # Vec 1: [1, 0]
    # Vec 2: [0, 1]
    # Sim: 0
    
    with patch.object(semantic_engine, 'get_embedding') as mock_embed:
        # Definir side effects
        def side_effect(text):
            if text == "anchor text":
                return [1.0, 0.0]
            if text == "input text match":
                return [0.9, 0.1] # High similarity
            if text == "input text no match":
                return [0.0, 1.0] # Low similarity
            return None
        
        mock_embed.side_effect = side_effect
        semantic_engine.enabled = True
        
        candidates = {"rule_1": "anchor text"}
        
        # Case 1: Match
        match = semantic_engine.find_match("input text match", candidates, threshold=0.8)
        assert match is not None
        assert match["id"] == "rule_1"
        
        # Case 2: No Match
        no_match = semantic_engine.find_match("input text no match", candidates, threshold=0.8)
        assert no_match is None

def test_cosine_similarity(semantic_engine):
    vec_a = [1, 0, 0]
    vec_b = [1, 0, 0]
    assert semantic_engine.cosine_similarity(vec_a, vec_b) == 1.0
    
    vec_c = [0, 1, 0]
    assert semantic_engine.cosine_similarity(vec_a, vec_c) == 0.0
