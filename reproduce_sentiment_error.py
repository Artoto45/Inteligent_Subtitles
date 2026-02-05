
import sys
import os

# Ensure src is in path
sys.path.append(os.getcwd())

from src.ai.sentiment import LocalSentiment

def test_sentiment():
    print("--- Testing LocalSentiment ---")
    try:
        ls = LocalSentiment()
        print("Initializing...")
        # Check if analyze triggers load
        result = ls.analyze("This is a great service! I love it.")
        print(f"Result (Positive): {result}")
        
        result_neg = ls.analyze("This is terrible. I hate it.")
        print(f"Result (Negative): {result_neg}")
        
        if result['label'] == 'error':
            print("FAILURE: Sentiment returned 'error'. Check logs.")
    except Exception as e:
        print(f"CRITICAL EXCEPTION: {e}")

if __name__ == "__main__":
    test_sentiment()
