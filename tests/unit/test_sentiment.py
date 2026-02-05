from src.ai.sentiment import LocalSentiment

def test_sentiment_positive(sentiment_analyzer):
    res = sentiment_analyzer.analyze("I love this service, it is amazing")
    assert res["label"] == "positive"
    assert res["score"] > 0

def test_sentiment_negative(sentiment_analyzer):
    res = sentiment_analyzer.analyze("This is terrible and very bad")
    assert res["label"] == "negative"
    assert res["score"] < 0

def test_sentiment_neutral(sentiment_analyzer):
    res = sentiment_analyzer.analyze("The sky is blue")
    # "The sky is blue" usually is neutral or slightly positive depending on model, 
    # but TextBlob is pretty deterministic.
    # Let's use something very dry.
    res = sentiment_analyzer.analyze("I am here")
    assert res["label"] == "neutral"

def test_empty_text(sentiment_analyzer):
    res = sentiment_analyzer.analyze("")
    assert res["label"] == "neutral"
    assert res["score"] == 0.0
