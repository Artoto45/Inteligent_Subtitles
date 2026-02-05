import pickle
import os
import sys

class CallPredictor:
    def __init__(self, model_dir='models'):
        self.model = None
        self.vectorizer = None
        self.model_path = os.path.join(model_dir, 'predictor.pkl')
        self.vec_path = os.path.join(model_dir, 'vectorizer.pkl')
        self._load_resources()

    def _load_resources(self):
        try:
            if not os.path.exists(self.model_path) or not os.path.exists(self.vec_path):
                print(f"⚠️ [Predictor] Models not found in {self.model_path}", file=sys.stderr)
                return

            with open(self.model_path, 'rb') as f:
                self.model = pickle.load(f)
            with open(self.vec_path, 'rb') as f:
                self.vectorizer = pickle.load(f)
                
            print("✅ [Predictor] Model loaded successfully.", file=sys.stderr)
        except Exception as e:
            print(f"❌ [Predictor] Load Error: {e}", file=sys.stderr)

    def predict_proba(self, text_history):
        """
        Returns probability of TRANSFER (0.0 to 1.0).
        Returns None if model not loaded or error.
        """
        if not self.model or not self.vectorizer:
            return None
            
        try:
            # Vectorize
            vec = self.vectorizer.transform([text_history])
            
            # Predict Probabilities
            # classes_ are [0, 1] usually. We want prob corresponding to class 1.
            probs = self.model.predict_proba(vec)[0]
            
            # Find index of class 1
            idx_1 = -1
            for i, class_label in enumerate(self.model.classes_):
                if class_label == 1:
                    idx_1 = i
                    break
            
            if idx_1 != -1:
                return probs[idx_1]
            return 0.0
            
        except Exception as e:
            print(f"❌ [Predictor] Inference Error: {e}", file=sys.stderr)
            return None
