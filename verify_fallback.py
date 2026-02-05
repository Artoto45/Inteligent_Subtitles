
import sys
import unittest
from unittest.mock import patch

# Ensure src is in path
import os
sys.path.append(os.getcwd())

from src.ai.sentiment import LocalSentiment

class TestSentimentFallback(unittest.TestCase):
    def test_fallback_on_import_error(self):
        print("\n--- Testing Fallback Mechanism ---")
        
        # Mock transformers import to fail
        with patch.dict(sys.modules, {'transformers': None}):
            ls = LocalSentiment()
            
            # This should trigger the exception and switch to fallback
            print("Analyzing text with mocked failure...")
            result = ls.analyze("This is fantastic!")
            
            print(f"Result: {result}")
            
            # Verify it used fallback
            self.assertTrue(ls.use_fallback, "Should have enabled use_fallback")
            self.assertEqual(result.get('model'), 'textblob', "Should return textblob model indicator")
            self.assertEqual(result['label'], 'positive', "Should still detect positive sentiment")

    def test_fallback_on_execution_error(self):
        print("\n--- Testing Fallback on Execution Error ---")
        ls = LocalSentiment()
        
        # Mock pipeline to raise exception
        ls.pipeline = lambda x: (_ for _ in ()).throw(Exception("Pipeline Crashed"))
        
        result = ls.analyze("This is bad.")
        print(f"Result: {result}")
        
        self.assertTrue(ls.use_fallback, "Should have switched to fallback after crash")
        self.assertEqual(result['label'], 'negative')

if __name__ == '__main__':
    unittest.main()
