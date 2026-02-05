import logging
import sys
from typing import Dict, Any

# Lazy import transformers to avoid startup bottleneck
transformers = None

logger = logging.getLogger("LocalSentiment")

class LocalSentiment:
    """
    Análisis de sentimiento local usando DistilBERT Multilingual.
    Reemplaza a TextBlob y APIs costosas.
    """
    def __init__(self):
        self.pipeline = None
        self.model_name = "lxyuan/distilbert-base-multilingual-cased-sentiments-student"
        self.use_fallback = False # Trigger TextBlob if main model fails

    def _load_model(self):
        global transformers
        if self.pipeline or self.use_fallback:
            return

        try:
            logger.info(f"Loading Sentiment Model: {self.model_name}...")
            if transformers is None:
                import transformers
            
            from transformers import pipeline
            
            # top_k=None returns all scores, we just want top 1
            self.pipeline = pipeline(
                "sentiment-analysis", 
                model=self.model_name,
                top_k=1
            )
            logger.info("Sentiment Model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load Sentiment Model: {e}. Switching to FALLBACK (TextBlob).")
            self.pipeline = None
            self.use_fallback = True

    def analyze(self, text: str) -> Dict[str, Any]:
        """
        Returns {
            "score": float (-1.0 to 1.0),
            "label": str ("positive", "negative", "neutral")
        }
        """
        if not text or len(text.strip()) < 3:
            return {"score": 0.0, "label": "neutral"}

        if not self.pipeline and not self.use_fallback:
            self._load_model()
        
        # FALLBACK LOGIC
        if self.use_fallback or not self.pipeline:
            try:
                from textblob import TextBlob
                blob = TextBlob(text)
                polarity = blob.sentiment.polarity # -1.0 to 1.0
                
                label = "neutral"
                if polarity > 0.1: label = "positive"
                elif polarity < -0.1: label = "negative"
                
                return {
                    "score": polarity,
                    "label": label, 
                    "confidence": abs(polarity),
                    "model": "textblob"
                }
            except Exception as e:
                logger.error(f"Fallback Sentiment Error: {e}")
                return {"score": 0.0, "label": "neutral"} # Never return error

        try:
            # Run inference
            # result example: [{'label': 'positive', 'score': 0.98}] or [[{'label':...}]]
            results = self.pipeline(text)
            
            # Flatten if nested list (common in some pipeline versions)
            if isinstance(results, list) and len(results) > 0 and isinstance(results[0], list):
                results = results[0]

            if not results:
                return {"score": 0.0, "label": "neutral"}
                
            top = results[0]
            label = top['label'].lower()
            confidence = top['score']
            
            # Map DistilBERT output to normalized score (-1 to 1)
            # This model typically returns 'positive', 'negative', 'neutral'
            score = 0.0
            if label == 'positive':
                score = confidence
            elif label == 'negative':
                score = -confidence
            else: # neutral
                score = 0.0
                
            return {
                "score": score,
                "label": label,
                "confidence": confidence
            }
            
        except Exception as e:
            logger.error(f"Sentiment analysis error: {e}. Switching to FALLBACK.")
            self.use_fallback = True
            return self.analyze(text) # Retry with fallback

