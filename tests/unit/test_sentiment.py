import pytest
from src.ai.sentiment import LocalSentiment

def test_local_sentiment_analysis():
    ls = LocalSentiment()
    
    # Positive
    res = ls.analyze("Me encanta este servicio, es fantástico.")
    assert res["label"] == "positive"
    assert res["score"] > 0
    
    # Negative
    res = ls.analyze("Odio esto, es una basura total.")
    assert res["label"] == "negative"
    assert res["score"] < 0
    
    # Neutral (short text)
    res = ls.analyze("ok")
    assert res["label"] == "neutral"
