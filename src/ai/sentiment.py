from textblob import TextBlob
import sys

class LocalSentiment:
    def __init__(self):
        try:
            # Test simple instantiation
            TextBlob("Start").sentiment
        except Exception as e:
            print(f"[Sentiment] Error initializing TextBlob: {e}", file=sys.stderr)

    def analyze(self, text: str) -> dict:
        """
        Returns {
            "score": float (-1.0 to 1.0),
            "label": str ("positive", "negative", "neutral")
        }
        """
        if not text:
            return {"score": 0.0, "label": "neutral"}

        try:
            blob = TextBlob(text)
            polarity = blob.sentiment.polarity
            
            # Simple thresholding
            if polarity > 0.1:
                label = "positive"
            elif polarity < -0.1:
                label = "negative"
            else:
                label = "neutral"
                
            return {
                "score": polarity,
                "label": label
            }
        except Exception as e:
            print(f"[Sentiment] Analysis error: {e}", file=sys.stderr)
            return {"score": 0.0, "label": "neutral"}
